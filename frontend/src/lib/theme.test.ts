import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

/**
 * The colour theme's rule (2026-12-18): the system decides until the user chooses; a choice is
 * remembered while it differs from the system's; blocked storage costs the memory, never the
 * switch. `public/theme-init.js` applies the same rule before the first paint and is held by
 * `styles/themes.node.test.ts`.
 *
 * The module keeps a choice that storage refused in module state, so each test imports a fresh
 * copy.
 */

type ThemeModule = typeof import('./theme')

const KEY = 'hotel-intel.theme'
const root = document.documentElement

let theme: ThemeModule
let stop: (() => void) | undefined

/** A `prefers-color-scheme: dark` the test controls. jsdom evaluates no media queries. */
function stubSystem(initiallyDark: boolean) {
  let dark = initiallyDark
  const listeners = new Set<() => void>()
  vi.stubGlobal('matchMedia', (query: string) => ({
    get matches() {
      return query === '(prefers-color-scheme: dark)' && dark
    },
    addEventListener: (_type: string, listener: () => void) => {
      listeners.add(listener)
    },
    removeEventListener: (_type: string, listener: () => void) => {
      listeners.delete(listener)
    },
  }))
  return {
    /** The system's preference changes, and the browser tells whoever listens. */
    turn(nextDark: boolean) {
      dark = nextDark
      for (const listener of [...listeners]) {
        listener()
      }
    },
  }
}

beforeEach(async () => {
  vi.resetModules()
  theme = await import('./theme')
  window.localStorage.clear()
  root.removeAttribute('data-theme')
  root.removeAttribute('data-theme-switching')
})

afterEach(() => {
  stop?.()
  stop = undefined
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

describe('the colour theme', () => {
  it('follows the system preference while no choice stands', () => {
    const system = stubSystem(true)
    stop = theme.initTheme()
    expect(root).toHaveAttribute('data-theme', 'dark')

    system.turn(false)

    expect(root).toHaveAttribute('data-theme', 'light')
  })

  it('keeps a stored choice when the system preference changes', () => {
    window.localStorage.setItem(KEY, 'light')
    const system = stubSystem(true)
    stop = theme.initTheme()
    expect(root).toHaveAttribute('data-theme', 'light')

    system.turn(false)
    system.turn(true)

    expect(root).toHaveAttribute('data-theme', 'light')
  })

  it('remembers a choice that differs from the system preference', () => {
    stubSystem(false)
    stop = theme.initTheme()

    theme.setTheme('dark')

    expect(root).toHaveAttribute('data-theme', 'dark')
    expect(window.localStorage.getItem(KEY)).toBe('dark')
  })

  it('forgets a choice that matches the system preference, and follows the system again', () => {
    const system = stubSystem(false)
    stop = theme.initTheme()
    theme.setTheme('dark')

    theme.setTheme('light')

    expect(window.localStorage.getItem(KEY)).toBeNull()
    system.turn(true)
    expect(root).toHaveAttribute('data-theme', 'dark')
  })

  it('ignores a stored value that is not a theme', () => {
    window.localStorage.setItem(KEY, 'sepia')
    stubSystem(true)

    stop = theme.initTheme()

    expect(root).toHaveAttribute('data-theme', 'dark')
  })

  it('keeps a choice for the life of the page when storage is blocked', () => {
    const refuse = () => {
      throw new DOMException('The operation is insecure.', 'SecurityError')
    }
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(refuse)
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(refuse)
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(refuse)
    const system = stubSystem(false)
    stop = theme.initTheme()
    expect(root).toHaveAttribute('data-theme', 'light')

    theme.setTheme('dark')
    // The system speaks again while the unstored choice stands; the choice still wins.
    system.turn(false)

    expect(root).toHaveAttribute('data-theme', 'dark')
  })

  it('turns transitions off for the switch, and only for the switch', () => {
    vi.useFakeTimers()
    stubSystem(false)

    theme.setTheme('dark')

    expect(root).toHaveAttribute('data-theme-switching')
    vi.runAllTimers()
    expect(root).not.toHaveAttribute('data-theme-switching')
    expect(root).toHaveAttribute('data-theme', 'dark')
  })

  it('follows a choice made in another tab', () => {
    stubSystem(false)
    stop = theme.initTheme()

    window.localStorage.setItem(KEY, 'dark')
    window.dispatchEvent(new StorageEvent('storage', { key: KEY }))

    expect(root).toHaveAttribute('data-theme', 'dark')
  })

  it('shows light where the system preference cannot be read, and still switches', () => {
    // jsdom has no `matchMedia`, like a browser too old to report the preference.
    stop = theme.initTheme()
    expect(root).toHaveAttribute('data-theme', 'light')

    theme.setTheme('dark')

    expect(root).toHaveAttribute('data-theme', 'dark')
    expect(window.localStorage.getItem(KEY)).toBe('dark')
  })
})
