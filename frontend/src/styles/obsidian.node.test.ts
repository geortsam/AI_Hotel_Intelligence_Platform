import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * The "Obsidian & bioluminescence" restyle (2026-12-07), asserted against the source.
 *
 * Like `polish-pass.node.test.ts`: these tests run with CSS off and jsdom has neither layout
 * nor media queries, so a rendering test cannot see the rules below. They hold the parts of the
 * restyle that protect people rather than decorate the page:
 *
 * * a cyan fill carries ink, never white (white on `#38bdf8` is 2.1:1, ink is 9.4:1);
 * * a listing card lifts only where something can hover, and stays still under reduced motion;
 * * glass falls back to a solid surface where the browser cannot blur behind it, so text is
 *   never laid over an unblurred see-through panel;
 * * a focused field keeps its outline beside the new glow, so focus never rests on a shadow
 *   that forced-colours mode removes.
 */

const SRC = join(process.cwd(), 'src')

/** A stylesheet by its path under `src/`, written with forward slashes. */
function css(path: string): string {
  return readFileSync(join(SRC, ...path.split('/')), 'utf8')
}

/** The stylesheet without comments, whitespace collapsed. */
function flat(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ')
}

/** The declarations of the first rule for `selector`, whitespace collapsed, or ''. */
function rule(text: string, selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\>]/g, '\\$&')
  const match = new RegExp(`(?:^|[{}])\\s*${escaped}\\s*\\{([^}]*)\\}`).exec(flat(text))
  return match ? match[1]!.replace(/\s+/g, ' ').trim() : ''
}

/** The body of one at-rule block (`@media …`, `@supports …`), braces balanced, or ''. */
function block(text: string, prelude: string): string {
  const source = flat(text)
  const start = source.indexOf(`${prelude} {`)
  if (start < 0) {
    return ''
  }
  let depth = 0
  for (let index = source.indexOf('{', start); index < source.length; index += 1) {
    if (source[index] === '{') {
      depth += 1
    } else if (source[index] === '}') {
      depth -= 1
      if (depth === 0) {
        return source.slice(source.indexOf('{', start) + 1, index)
      }
    }
  }
  return ''
}

/** Every top-level rule for `selector` outside the at-rule blocks, joined. */
function outside(text: string, selector: string): string {
  let source = flat(text)
  for (;;) {
    const start = source.search(/@(media|supports)/)
    if (start < 0) {
      break
    }
    const prelude = source.slice(start, source.indexOf('{', start)).trim()
    source = source.slice(0, start) + source.slice(start).replace(`${prelude} {${block(source, prelude)}}`, '')
  }
  const escaped = selector.replace(/[.*+?^${}()|[\]\\>]/g, '\\$&')
  return [...source.matchAll(new RegExp(`(?:^|[{}])\\s*${escaped}\\s*\\{([^}]*)\\}`, 'g'))]
    .map((match) => match[1]!.trim())
    .join(' ')
}

const GLASS = '@supports (backdrop-filter: blur(1px))'

/** A cyan fill carries ink: 9.4:1, where white would be 2.1:1. */
function expectInk(path: string, selector: string): void {
  const declarations = rule(css(path), selector)
  expect(declarations).toContain('background: var(--color-primary);')
  expect(declarations).toContain('color: var(--color-on-primary);')
  expect(declarations).not.toContain('--color-text-inverse')
}

/** The card lifts only inside `(hover: hover)`, and reduced motion takes the movement away. */
function expectLift(path: string): void {
  const text = css(path)
  expect(outside(text, '.card:hover')).toBe('')
  expect(outside(text, '.card')).not.toContain('transform:')
  expect(rule(block(text, '@media (hover: hover)'), '.card:hover')).toContain('transform: translateY(-6px);')
  expect(rule(block(text, '@media (prefers-reduced-motion: reduce)'), '.card:hover')).toBe('transform: none;')
}

/** The translucent fill appears only where the browser blurs behind it. */
function expectSolidFallback(path: string, selector: string): void {
  const text = css(path)
  expect(outside(text, selector)).toContain('background: var(--color-surface);')
  expect(outside(text, selector)).not.toContain('--glass-bg')
  const glass = rule(block(text, GLASS), selector)
  expect(glass).toContain('background: var(--glass-bg);')
  expect(glass).toContain('backdrop-filter: var(--glass-blur);')
}

describe('the obsidian restyle', () => {
  it('puts ink, not white, on the primary button’s cyan fill', () => {
    expect(css('styles/tokens.css')).toContain('--color-on-primary: #07080b;')
    expectInk('components/ui/Button.module.css', '.primary')
  })

  it('puts ink on the skip link’s cyan fill', () => {
    expectInk('components/layout/AppShell.module.css', '.skipLink')
  })

  it('puts ink on the selected dashboard period', () => {
    expectInk('features/dashboard/PeriodSelector.module.css', '.input:checked + .optionLabel')
  })

  it('puts ink on the selected ledger kind', () => {
    expectInk('pages/FinancialsPage.module.css', '.kindInput:checked + .kindLabel')
  })

  it('puts ink on the selected availability mode', () => {
    expectInk('features/availability/AvailabilityForm.module.css', '.modeInput:checked + .modeLabel')
  })

  it('lifts the shared listing cards only on hover, and not under reduced motion', () => {
    expectLift('components/ui/DataTable.module.css')
  })

  it('lifts a booking card only on hover, and not under reduced motion', () => {
    expectLift('features/bookings/BookingCards.module.css')
  })

  it('lifts a ledger card only on hover, and not under reduced motion', () => {
    expectLift('features/finance/LedgerCards.module.css')
  })

  it('lifts a guest card only on hover, and not under reduced motion', () => {
    expectLift('features/guests/GuestCards.module.css')
  })

  it('lifts a room card only on hover, and not under reduced motion', () => {
    expectLift('features/rooms/RoomCards.module.css')
  })

  it('lifts a review card only on hover, and not under reduced motion', () => {
    expectLift('features/reviews/ReviewCard.module.css')
  })

  it('keeps a card solid where the browser cannot blur behind its glass', () => {
    expectSolidFallback('components/ui/Card.module.css', '.card')
  })

  it('keeps the table frame solid where the browser cannot blur behind its glass', () => {
    expectSolidFallback('components/ui/DataTable.module.css', '.scroll')
  })

  it('keeps the sidebar solid where the browser cannot blur behind its glass', () => {
    expectSolidFallback('components/layout/Sidebar.module.css', '.sidebar')
  })

  it('keeps the booking filter bar solid where the browser cannot blur behind its glass', () => {
    expectSolidFallback('features/bookings/BookingFilters.module.css', '.bar')
  })

  it('keeps the header solid where the browser cannot blur behind its glass', () => {
    const text = css('components/layout/Header.module.css')
    expect(outside(text, '.header')).toContain('background: var(--color-bg);')
    expect(outside(text, '.header')).not.toContain('--glass-bg')
    expect(rule(block(text, GLASS), '.header')).toContain('background: var(--glass-bg);')
  })

  it('keeps the outline on a focused field beside the glow', () => {
    const focused = rule(
      css('components/ui/Form.module.css'),
      '.input:focus-visible, .select:focus-visible, .textarea:focus-visible',
    )
    expect(focused).toContain('outline: 2px solid var(--color-focus);')
    expect(focused).toContain('var(--glow-focus)')
  })
})
