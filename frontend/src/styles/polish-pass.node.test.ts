import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * The stylesheet half of the UI polish pass P1-P5 (2026-11-28), asserted against the source.
 *
 * These tests run with CSS off, and jsdom has neither layout nor media queries (see
 * `vitest.config.ts`), so a rendering test cannot see any of the rules below. The CI
 * responsive audit holds their effect in a real browser -- no sideways scroll at 375, 768 and
 * 1440px, and the Analytics tables fitting their cards. These hold the rules themselves, the
 * way `analytics/architecture.node.test.ts` holds the A9 fix's:
 *
 * * P1: the Reviews panels share a row only from 1280px, where the channel table fits its
 *   half; a review card's rating stays top-right in a two-column header that cannot wrap;
 * * P2: the header's area title goes below 640px, where it truncated to a few letters; page
 *   descriptions keep a 75ch measure; the dashboard's section titles match `SectionHeader`'s;
 * * P3: an empty date input reads as a placeholder; the browser's own search-clear button is
 *   gone from the booking filters, which have their own "Clear";
 * * P4/P5: category codes and insight metric names are set in the interface face, not
 *   monospace. (P5 also set the names in capitals; since the 2026-12-18 restyle every label is
 *   in sentence case.)
 */

const SRC = join(process.cwd(), 'src')

function css(...path: string[]): string {
  return readFileSync(join(SRC, ...path), 'utf8')
}

/** The stylesheet without comments, whitespace collapsed. */
function flat(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ')
}

/** The declarations of one top-level-or-nested rule, whitespace collapsed. */
function rule(text: string, selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\>]/g, '\\$&')
  const match = new RegExp(`(?:^|[{}])\\s*${escaped}\\s*\\{([^}]*)\\}`).exec(flat(text))
  return match ? match[1]!.replace(/\s+/g, ' ').trim() : ''
}

/** The body of one `@media` block, braces balanced, or '' when there is none. */
function media(text: string, query: string): string {
  const source = flat(text)
  const start = source.indexOf(`@media ${query} {`)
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

/** A rule's declarations outside every `@media` block. */
function base(text: string, selector: string): string {
  let source = flat(text)
  for (;;) {
    const start = source.indexOf('@media')
    if (start < 0) {
      return rule(source, selector)
    }
    const query = source.slice(start + '@media '.length, source.indexOf('{', start)).trim()
    source = source.slice(0, start) + source.slice(start).replace(`@media ${query} {${media(source, query)}}`, '')
  }
}

describe('the polish pass stylesheets (P1-P5)', () => {
  it('puts the review panels side by side only from 1280px, one per row below it (P1)', () => {
    const summary = css('features', 'reviews', 'ReviewSummary.module.css')
    expect(base(summary, '.panels')).toBe('display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--space-4);')
    expect(rule(media(summary, '(min-width: 1280px)'), '.panels')).toBe(
      'grid-template-columns: repeat(2, minmax(0, 1fr));',
    )
  })

  it('keeps a review card’s rating top-right in a header that cannot wrap (P1)', () => {
    const header = rule(css('features', 'reviews', 'ReviewCard.module.css'), '.header')
    expect(header).toContain('display: grid;')
    expect(header).toContain('grid-template-columns: minmax(0, 1fr) auto;')
    expect(header).not.toContain('flex-wrap')
  })

  it('hides the header’s area title below 640px, where it truncated (P2)', () => {
    const header = css('components', 'layout', 'Header.module.css')
    expect(rule(media(header, '(max-width: 639px)'), '.title')).toBe('display: none;')
    expect(base(header, '.title')).not.toContain('display: none')
  })

  it('caps a page description at a readable 75ch (P2)', () => {
    expect(rule(css('components', 'ui', 'SectionHeader.module.css'), '.description')).toContain('max-width: 75ch;')
  })

  it('sets the dashboard’s section titles at SectionHeader’s size (P2)', () => {
    const sectionHeader = rule(css('components', 'ui', 'SectionHeader.module.css'), '.title')
    const dashboard = rule(css('pages', 'DashboardPage.module.css'), '.sectionTitle')
    expect(sectionHeader).toContain('font-size: var(--text-xl);')
    expect(dashboard).toContain('font-size: var(--text-xl);')
  })

  it('draws an empty date input’s prompt in the placeholder colour (P3)', () => {
    expect(rule(css('components', 'ui', 'Form.module.css'), ".input[type='date'][value='']::-webkit-datetime-edit")).toBe(
      'color: var(--color-text-subtle);',
    )
  })

  it('removes the browser’s own clear button from the booking search (P3)', () => {
    expect(
      rule(css('features', 'bookings', 'BookingFilters.module.css'), '.input::-webkit-search-cancel-button'),
    ).toBe('appearance: none;')
  })

  it('sets category codes in the interface face, not monospace (P4)', () => {
    const code = rule(css('features', 'analytics', 'BreakdownTable.module.css'), '.code')
    expect(code).toContain('font-family: var(--font-sans);')
    expect(code).not.toContain('mono')
  })

  it('sets insight metric names as field labels in the interface face (P5)', () => {
    const name = rule(css('features', 'intelligence', 'InsightList.module.css'), '.metricName')
    expect(name).toContain('font-family: var(--font-sans);')
    expect(name).not.toContain('mono')
  })
})
