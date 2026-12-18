import { readdirSync, readFileSync } from 'node:fs'
import { join, relative, sep } from 'node:path'
import { runInNewContext } from 'node:vm'
import { describe, expect, it } from 'vitest'

/**
 * The light and dark themes (2026-12-18), asserted against the source.
 *
 * Like `polish-pass.node.test.ts`: these tests run with CSS off, and jsdom has neither layout
 * nor media queries, so a rendering test cannot see the rules below. They hold what the themes
 * promise the people using them, rather than how either looks:
 *
 * * every colour token is defined in both themes, so nothing in the dark theme silently keeps
 *   a light value;
 * * every text colour keeps 4.5:1 and every control boundary 3:1 on the grounds it is drawn on,
 *   in both themes -- recomputed here from `tokens.css`, not copied from its comments;
 * * every panel is solid: nothing is blurred behind, nothing glows;
 * * a hover changes colour, edge and shadow, never position or size; a card's hover is kept to
 *   pointers that can hover, since on a touch screen it sticks after the tap; and no hover sets
 *   white text, which the light theme would lose against a light fill;
 * * the chosen option of a switch is a control lifted onto its track, readable by shape;
 * * a focused field keeps its outline;
 * * no label is set in capitals;
 * * the theme is applied before the first paint by a script the content security policy runs,
 *   following the same rule as `lib/theme.ts`, and served so a deployment cannot leave an old
 *   copy behind.
 */

const FRONTEND = process.cwd()
const SRC = join(FRONTEND, 'src')

/** A stylesheet by its path under `src/`, written with forward slashes. */
function css(path: string): string {
  return readFileSync(join(SRC, ...path.split('/')), 'utf8')
}

/** Every stylesheet under `src/`, keyed by its path there with forward slashes. */
function stylesheets(): Map<string, string> {
  const found = new Map<string, string>()
  const walk = (directory: string) => {
    for (const entry of readdirSync(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name)
      if (entry.isDirectory()) {
        walk(path)
      } else if (entry.name.endsWith('.css')) {
        found.set(relative(SRC, path).split(sep).join('/'), readFileSync(path, 'utf8'))
      }
    }
  }
  walk(SRC)
  return found
}

interface Rule {
  /** The selector list, whitespace collapsed. */
  readonly selector: string
  /** The declarations, whitespace collapsed. */
  readonly body: string
  /** The at-rule preludes the rule sits inside, outermost first. */
  readonly within: readonly string[]
}

/** Every style rule in a stylesheet, with the at-rules around it. Comments are ignored. */
function rules(text: string): Rule[] {
  const source = text
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/@(?:import|charset)[^;{]*;/g, '')
    .replace(/\s+/g, ' ')
  const found: Rule[] = []
  const within: string[] = []
  let cursor = 0
  for (;;) {
    const open = source.indexOf('{', cursor)
    const close = source.indexOf('}', cursor)
    if (close >= 0 && (open < 0 || close < open)) {
      within.pop()
      cursor = close + 1
      continue
    }
    if (open < 0) {
      return found
    }
    const prelude = source.slice(cursor, open).trim()
    if (prelude.startsWith('@')) {
      within.push(prelude)
      cursor = open + 1
      continue
    }
    const end = source.indexOf('}', open)
    found.push({ selector: prelude, body: source.slice(open + 1, end).trim(), within: [...within] })
    cursor = end + 1
  }
}

/** Every rule of every stylesheet, each with the path it came from. */
const ALL_RULES = [...stylesheets()].flatMap(([path, text]) =>
  rules(text).map((rule) => ({ path, ...rule })),
)

// --- the two themes ------------------------------------------------------------------------

/** The custom properties a rule declares. A quoted value (a data URI) may hold a semicolon. */
function properties(body: string): Map<string, string> {
  const found = new Map<string, string>()
  for (const match of body.matchAll(/(--[\w-]+)\s*:\s*((?:[^;"]|"[^"]*")+);/g)) {
    found.set(match[1]!, match[2]!.trim())
  }
  return found
}

const TOKEN_RULES = rules(css('styles/tokens.css'))
const LIGHT = properties(TOKEN_RULES.find((rule) => rule.selector === ':root' && rule.within.length === 0)!.body)
const DARK = properties(TOKEN_RULES.find((rule) => rule.selector === ":root[data-theme='dark']")!.body)

/** The tokens a theme sets: colours, chart colours, shadows and the chevron drawn in one. */
function isThemed(name: string): boolean {
  return /^--(color|chart|shadow)-/.test(name) || name === '--select-chevron'
}

type Theme = 'light' | 'dark'
type Rgb = readonly [number, number, number]

/** A token's value in `theme`, following `var(--…)` references. */
function token(theme: Theme, name: string): string {
  const value = (theme === 'dark' ? DARK.get(name) : undefined) ?? LIGHT.get(name)
  if (value === undefined) {
    throw new Error(`${name} is not defined`)
  }
  const reference = /^var\((--[\w-]+)\)$/.exec(value)
  return reference ? token(theme, reference[1]!) : value
}

/** A solid colour, or a translucent one with the opaque ground it is laid over. */
function colour(value: string, ground?: Rgb): Rgb {
  const hex = /^#([0-9a-f]{6})$/i.exec(value)
  if (hex) {
    const n = Number.parseInt(hex[1]!, 16)
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
  }
  const rgba = /^rgba\((\d+), (\d+), (\d+), ([\d.]+)\)$/.exec(value)
  if (rgba && ground) {
    const alpha = Number(rgba[4])
    return [1, 2, 3].map((i) => Number(rgba[i]) * alpha + ground[i - 1]! * (1 - alpha)) as unknown as Rgb
  }
  throw new Error(`not a colour this test can measure: ${value}`)
}

function luminance([r, g, b]: Rgb): number {
  const channel = (value: number) => {
    const c = value / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

/** The WCAG 2 contrast ratio of two opaque colours. */
function contrast(a: Rgb, b: Rgb): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (light! + 0.05) / (dark! + 0.05)
}

const GROUNDS = ['--color-bg', '--color-surface', '--color-surface-raised', '--color-surface-hover']
const TEXTS = [
  '--color-text',
  '--color-text-muted',
  '--color-text-subtle',
  '--color-primary-text',
  '--color-accent-text',
  '--color-success-text',
  '--color-warning-text',
  '--color-danger-text',
  '--color-info-text',
]
const STATUSES = ['success', 'warning', 'danger', 'info']

/** Every pair below its floor in `theme`, as readable lines; empty when all pass. */
function shortfalls(theme: Theme): string[] {
  const failures: string[] = []
  const solid = (name: string) => colour(token(theme, name))
  const check = (fg: string, bg: string, ratio: number, floor: number) => {
    if (ratio < floor) {
      failures.push(`${fg} on ${bg}: ${ratio.toFixed(2)}:1, below ${floor}:1`)
    }
  }
  for (const ground of GROUNDS) {
    for (const text of TEXTS) {
      check(text, ground, contrast(solid(text), solid(ground)), 4.5)
    }
    for (const boundary of ['--color-border-strong', '--color-focus']) {
      check(boundary, ground, contrast(solid(boundary), solid(ground)), 3)
    }
  }
  for (const ground of ['--color-field', '--color-control']) {
    for (const text of ['--color-text', '--color-text-muted', '--color-text-subtle']) {
      check(text, ground, contrast(solid(text), solid(ground)), 4.5)
    }
  }
  const fills: [string, string][] = [
    ['--color-on-primary', '--color-primary'],
    ['--color-on-primary', '--color-primary-hover'],
    ['--color-on-primary', '--color-primary-active'],
    ['--color-text-inverse', '--color-danger'],
    ['--color-text-inverse', '--color-danger-hover'],
    ['--color-on-accent', '--color-accent'],
  ]
  for (const [text, fill] of fills) {
    check(text, fill, contrast(solid(text), solid(fill)), 4.5)
  }
  // A badge: the status text on its own tint, laid over a panel or a tinted panel.
  for (const panel of ['--color-surface', '--color-surface-raised']) {
    const tints: [string, string][] = [
      ['--color-primary-text', '--color-primary-soft'],
      ...STATUSES.map((status): [string, string] => [`--color-${status}-text`, `--color-${status}-soft`]),
    ]
    for (const [text, tint] of tints) {
      const fill = colour(token(theme, tint), solid(panel))
      check(text, `${tint} over ${panel}`, contrast(solid(text), fill), 4.5)
    }
  }
  // A chart's marks are graphics: 3:1 against the panel and the tinted panel they are drawn on.
  for (const panel of ['--color-surface', '--color-surface-raised']) {
    for (const mark of ['--chart-1', '--chart-2', '--chart-3', '--chart-4', '--chart-5', '--chart-6', '--chart-forecast']) {
      check(mark, panel, contrast(solid(mark), solid(panel)), 3)
    }
  }
  return failures
}

describe('the two themes', () => {
  it('defines every colour token in both themes, and nothing else in the dark one', () => {
    const light = [...LIGHT.keys()].filter(isThemed).sort()
    expect(light.length).toBeGreaterThan(40)
    expect([...DARK.keys()].sort()).toEqual(light)
  })

  it('keeps every text colour at 4.5:1 and every boundary at 3:1 in the light theme', () => {
    expect(shortfalls('light')).toEqual([])
  })

  it('keeps every text colour at 4.5:1 and every boundary at 3:1 in the dark theme', () => {
    expect(shortfalls('dark')).toEqual([])
  })

  it('sets the browser controls and scrollbars to the theme', () => {
    expect(TOKEN_RULES.find((rule) => rule.selector === ':root')!.body).toContain('color-scheme: light;')
    expect(TOKEN_RULES.find((rule) => rule.selector === ":root[data-theme='dark']")!.body).toContain(
      'color-scheme: dark;',
    )
    // The thumb at the boundary colour measured above at 3:1, on whatever ground is beneath it.
    expect(rules(css('styles/base.css')).find((rule) => rule.selector === 'html')?.body).toBe(
      'scrollbar-color: var(--color-border-strong) transparent;',
    )
  })
})

// --- the surfaces and their hovers -----------------------------------------------------------

/** The stylesheets that draw a list as cards below 1024px. */
const LISTING_CARDS = [
  'components/ui/DataTable.module.css',
  'features/bookings/BookingCards.module.css',
  'features/finance/LedgerCards.module.css',
  'features/guests/GuestCards.module.css',
  'features/rooms/RoomCards.module.css',
]

describe('the surfaces', () => {
  it('draws every panel solid: nothing blurred behind it, nothing glowing around it', () => {
    expect(ALL_RULES.filter((rule) => /backdrop-filter|filter: blur/.test(rule.body))).toEqual([])
    expect([...LIGHT.keys(), ...DARK.keys()].filter((name) => /glass|glow|bevel|wash|bloom|aura/.test(name))).toEqual([])
    // The loading shimmer is the one gradient: a placeholder's sheen, not a surface's depth.
    expect(
      ALL_RULES.filter((rule) => rule.body.includes('gradient(')).map((rule) => `${rule.path} ${rule.selector}`),
    ).toEqual(['components/ui/Skeleton.module.css .skeleton'])
  })

  it('pairs every primary fill with the text colour made for it', () => {
    const filled = ALL_RULES.filter((rule) => rule.body.includes('background: var(--color-primary);'))
    expect(filled.length).toBeGreaterThan(0)
    for (const rule of filled) {
      expect(rule.body, `${rule.path} ${rule.selector}`).toContain('color: var(--color-on-primary);')
    }
  })

  it('lifts the chosen option of every switch onto its track, in the text measured on it', () => {
    // Text on the control colour is one of the pairs measured above; the 3:1 ring lets the
    // choice read by shape, not by colour alone.
    const chosen: [string, string][] = [
      ['features/dashboard/PeriodSelector.module.css', '.input:checked + .optionLabel'],
      ['pages/FinancialsPage.module.css', '.kindInput:checked + .kindLabel'],
      ['features/availability/AvailabilityForm.module.css', '.modeInput:checked + .modeLabel'],
    ]
    for (const [path, selector] of chosen) {
      const rule = rules(css(path)).find((candidate) => candidate.selector === selector)
      expect(rule?.body, path).toContain('background: var(--color-control);')
      expect(rule?.body, path).toContain('color: var(--color-text);')
      expect(rule?.body, path).toContain('inset 0 0 0 1px var(--color-border-strong)')
    }
  })

  it('never moves or resizes a thing that is hovered or pressed', () => {
    const moving = ALL_RULES.filter(
      (rule) => /:(hover|active)\b/.test(rule.selector) && /(^|[\s;])(transform|translate|scale|rotate)\s*:/.test(rule.body),
    )
    expect(moving.map((rule) => `${rule.path} ${rule.selector}`)).toEqual([])
  })

  it('never sets hovered text in white, which the light theme would lose', () => {
    const white = ALL_RULES.filter(
      (rule) => rule.selector.includes(':hover') && rule.body.includes('color: var(--color-text-inverse)'),
    )
    expect(white.map((rule) => `${rule.path} ${rule.selector}`)).toEqual([])
  })

  it('keeps every listing card hover to pointers that can hover, its edge and shadow the only change', () => {
    for (const path of LISTING_CARDS) {
      const hovers = rules(css(path)).filter((rule) => rule.selector === '.card:hover')
      expect(hovers.length, path).toBeGreaterThan(0)
      for (const hover of hovers) {
        expect(hover.within, path).toEqual(['@media (hover: hover)'])
        expect(hover.body, path).toContain('border-color: var(--color-border-hover);')
        expect(hover.body, path).toContain('var(--shadow-md)')
      }
    }
  })

  it('keeps the outline on a focused field', () => {
    const focused = rules(css('components/ui/Form.module.css')).find(
      (rule) => rule.selector === '.input:focus-visible, .select:focus-visible, .textarea:focus-visible',
    )
    expect(focused?.body).toContain('outline: 2px solid var(--color-focus);')
    expect(focused?.body).toContain('border-color: var(--color-focus);')
  })

  it('sets no label in capitals: only a currency code field shows its value that way', () => {
    // An ISO 4217 code is written in capitals whatever is typed; a label is in sentence case.
    const capitals = ALL_RULES.filter((rule) => rule.body.includes('text-transform: uppercase'))
    expect(capitals.map((rule) => `${rule.path} ${rule.selector}`)).toEqual([
      'features/finance/LedgerForms.module.css .currency',
    ])
  })

  it('keeps the phone header to the controls once the theme switch joins them', () => {
    // Below 640px the section label had room for "Opera" beside the hotel picker, the switch and
    // sign-out; it goes, as the area title did in the polish pass (P2).
    const phone = rules(css('components/layout/Header.module.css')).filter(
      (rule) => rule.within.join() === '@media (max-width: 639px)',
    )
    expect(phone.find((rule) => rule.selector === '.breadcrumb')?.body).toBe('display: none;')
    expect(phone.find((rule) => rule.selector === '.title')?.body).toBe('display: none;')
  })

  it('stops every transition for the moment the theme switches', () => {
    const switching = rules(css('styles/base.css')).find((rule) =>
      rule.selector.startsWith(':root[data-theme-switching] *'),
    )
    expect(switching?.selector).toBe(
      ':root[data-theme-switching] *, :root[data-theme-switching] *::before, :root[data-theme-switching] *::after',
    )
    expect(switching?.body).toBe('transition: none !important;')
  })
})

// --- the theme before the first paint -------------------------------------------------------

const THEME_INIT = readFileSync(join(FRONTEND, 'public', 'theme-init.js'), 'utf8')

interface Start {
  /** What storage holds under the theme's key; `'blocked'` when reading it throws. */
  readonly stored: string | null | 'blocked'
  /** Whether the system asks for dark; null where `matchMedia` does not exist. */
  readonly systemDark: boolean | null
}

/** Run `theme-init.js` against a stand-in browser and return the theme it set. */
function themeAtFirstPaint({ stored, systemDark }: Start): string | undefined {
  const attributes = new Map<string, string>()
  const window: Record<string, unknown> = {
    localStorage: {
      getItem(key: string) {
        if (stored === 'blocked') {
          throw new Error('SecurityError: storage is disabled')
        }
        return key === 'hotel-intel.theme' ? stored : null
      },
    },
  }
  if (systemDark !== null) {
    window.matchMedia = (query: string) => ({
      matches: query === '(prefers-color-scheme: dark)' ? systemDark : false,
    })
  }
  const document = {
    documentElement: {
      setAttribute(name: string, value: string) {
        attributes.set(name, value)
      },
    },
  }
  runInNewContext(THEME_INIT, { window, document })
  return attributes.get('data-theme')
}

describe('the theme before the first paint', () => {
  it('applies a stored choice over the system preference', () => {
    expect(themeAtFirstPaint({ stored: 'dark', systemDark: false })).toBe('dark')
    expect(themeAtFirstPaint({ stored: 'light', systemDark: true })).toBe('light')
  })

  it('follows the system preference when no choice is stored', () => {
    expect(themeAtFirstPaint({ stored: null, systemDark: true })).toBe('dark')
    expect(themeAtFirstPaint({ stored: null, systemDark: false })).toBe('light')
    expect(themeAtFirstPaint({ stored: 'sepia', systemDark: true })).toBe('dark')
  })

  it('follows the system preference when storage is blocked', () => {
    expect(themeAtFirstPaint({ stored: 'blocked', systemDark: true })).toBe('dark')
    expect(themeAtFirstPaint({ stored: 'blocked', systemDark: false })).toBe('light')
  })

  it('shows the light theme when nothing says otherwise', () => {
    expect(themeAtFirstPaint({ stored: null, systemDark: null })).toBe('light')
  })

  it('reads the key the application writes', () => {
    expect(readFileSync(join(SRC, 'lib', 'theme.ts'), 'utf8')).toContain(
      "export const THEME_STORAGE_KEY = 'hotel-intel.theme'",
    )
  })

  it('is revalidated on every load, so a deployment never leaves an old copy running', () => {
    const conf = readFileSync(join(FRONTEND, 'nginx.conf'), 'utf8')
    const location = /location = \/theme-init\.js \{([^}]*)\}/.exec(conf)
    expect(location).not.toBeNull()
    expect(location![1]).toContain('add_header Cache-Control "no-cache" always;')
    expect(location![1]).toContain('add_header X-Content-Type-Options "nosniff"')
    expect(location![1]).toContain('try_files $uri =404;')
  })
})
