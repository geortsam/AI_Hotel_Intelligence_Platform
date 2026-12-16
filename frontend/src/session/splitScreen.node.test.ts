import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * The split screen of the sign-in, forgot-password and reset screens (UI-9), asserted against
 * the stylesheet they share. jsdom lays nothing out, and Vitest processes no CSS here, so the
 * rule is read from the source; the layout itself was checked in a real browser.
 *
 * From 1024px the brand block is placed absolutely over the left half, inside the panel that
 * holds the card. A transformed element -- or a positioned, filtered or contained one -- is
 * the containing block of its absolutely placed descendants. When the entrance rise was on the
 * panel, the brand sat on top of the card for the whole entrance, then jumped to its half.
 */

const SOURCE = readFileSync(join(process.cwd(), 'src', 'pages', 'LoginPage.module.css'), 'utf8')

/** Comments explain the rule; they must not trip it. */
const STYLES = SOURCE.replace(/\/\*[\s\S]*?\*\//g, '')

/** The declarations of every `.panel { ... }` rule, inside a media query or not. */
function panelRules(): string[] {
  return [...STYLES.matchAll(/(?:^|\n)\s*\.panel\s*\{([^}]*)\}/g)].map((match) => match[1])
}

describe('the split screen', () => {
  it('never makes the panel the containing block of the brand', () => {
    const rules = panelRules()
    expect(rules.length).toBeGreaterThan(0)
    for (const rule of rules) {
      expect(rule).not.toMatch(
        /(?:^|[\s;])(?:animation|transform|translate|scale|rotate|perspective|filter|backdrop-filter|will-change|contain|position)\s*:/,
      )
    }
  })

  it('rises the card in, and only fades the brand', () => {
    expect(STYLES).toMatch(/\.panel > :not\(\.brand\) \{\s*animation: login-in /)
    const fade = STYLES.match(/@keyframes login-fade \{([^@]*?)\n\}/)
    expect(fade).not.toBeNull()
    expect(fade![1]).toMatch(/opacity: 0/)
    expect(fade![1]).not.toMatch(/transform|translate/)
  })
})
