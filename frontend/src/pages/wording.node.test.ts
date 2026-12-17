import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * What the screens say, asserted against their source (Stage MR).
 *
 * The screens once explained the implementation to the people using them: a count was
 * "counted by the server across every page", a refused delete was what "the database" would
 * not do, a read-only code was "not something the API allows". A hotel's staff do not need to
 * know that a server, an API or a database exists, so each of those sentences now says what it
 * means for them instead. This test keeps it that way.
 *
 * Comments are stripped first: they are written for developers and may name anything. A
 * network failure may still say it "could not reach the server": that is how products put it,
 * and it tells the user what to check.
 */

const SRC = join(process.cwd(), 'src')

/** Where screen text lives: pages, their feature modules and the shared components. */
const SCANNED = ['pages', 'features', 'components']

const PHRASES: readonly (readonly [string, RegExp])[] = [
  ['mention of the API', /\bthe API\b/i],
  ['mention of an endpoint', /\bendpoints?\b/i],
  ['mention of the database', /\bthe database\b/i],
  ['work credited to the server', /\bby the server\b/i],
  ['copy called the server’s own', /\bserver(?:'|&rsquo;|’)s own\b/i],
  [
    'report of what the server recorded',
    /\bThe server (?:recorded|reported|reports|listed|searched|decides|checks)\b/,
  ],
]

/** Every non-test `.ts`/`.tsx` file under `directory`. */
function sources(directory: string): { name: string; text: string }[] {
  const found: { name: string; text: string }[] = []
  for (const entry of readdirSync(directory)) {
    const path = join(directory, entry)
    if (statSync(path).isDirectory()) {
      found.push(...sources(path))
    } else if (/\.tsx?$/.test(entry) && !entry.includes('.test.')) {
      found.push({ name: path.slice(SRC.length + 1), text: readFileSync(path, 'utf8') })
    }
  }
  return found
}

/** Comments explain the code to developers; they must not trip the rule. */
function withoutComments(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '')
}

const FILES = SCANNED.flatMap((directory) => sources(join(SRC, directory)))

describe('what the screens say', () => {
  it('reads every screen', () => {
    expect(FILES.length).toBeGreaterThan(100)
    expect(FILES.some((file) => file.name.endsWith('GuestsPage.tsx'))).toBe(true)
  })

  it.each(PHRASES)('contains no %s', (_label, pattern) => {
    const offenders = FILES.filter((file) => pattern.test(withoutComments(file.text))).map(
      (file) => file.name,
    )
    expect(offenders).toEqual([])
  })
})
