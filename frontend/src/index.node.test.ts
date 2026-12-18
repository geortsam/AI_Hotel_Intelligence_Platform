import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * The document-level facts no rendering test can see, asserted against the file the browser
 * actually loads.
 *
 * Two are A4's: `src/test/axe.ts` turns `html-has-lang` and `document-title` off, because a page
 * under test is mounted into jsdom's bare document rather than into `index.html`, and that is
 * only safe if the real document satisfies them. The third is the theme script's place in the
 * head (2026-12-18), which decides whether the first frame is drawn in the right theme.
 */
const INDEX_HTML = readFileSync(join(__dirname, '..', 'index.html'), 'utf8')

describe('index.html', () => {
  it('declares the page language, so screen readers pronounce it correctly', () => {
    expect(INDEX_HTML).toMatch(/<html[^>]*\slang="en"/)
  })

  it('sets the colour theme in the head, before the first paint', () => {
    // A classic script with no `defer`, `async` or `type="module"`: the parser runs it where it
    // stands, before the body is drawn. Any of the three would let a first frame through in the
    // wrong theme. External, because the content security policy runs no inline script.
    const head = INDEX_HTML.slice(0, INDEX_HTML.indexOf('</head>'))
    expect(head).toContain('<script src="/theme-init.js"></script>')
    expect(INDEX_HTML.match(/<script\b[^>]*theme-init[^>]*>/g)).toEqual(['<script src="/theme-init.js">'])
  })

  it('has a non-empty document title, so the tab and the window are named', () => {
    const title = INDEX_HTML.match(/<title>([^<]*)<\/title>/)
    expect(title).not.toBeNull()
    expect(title![1]!.trim()).not.toBe('')
  })
})
