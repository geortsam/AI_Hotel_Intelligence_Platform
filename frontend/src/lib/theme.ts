import { useSyncExternalStore } from 'react'

/**
 * The colour theme: light or dark (2026-12-18).
 *
 * ## Where the theme lives
 *
 * On the document, as `<html data-theme="light">` or `"dark"`, which `styles/tokens.css` reads.
 * `public/theme-init.js` sets it before the first paint -- a blocking script in `index.html`, so a
 * page is never drawn in one theme and repainted in the other -- and this module keeps it from
 * then on. The two must agree: the same storage key, the same two values, the same rule. This
 * module reads the theme back from the document rather than keeping a copy that could disagree.
 *
 * ## The rule
 *
 * The system's preference (`prefers-color-scheme`) decides until the user chooses. A choice is
 * remembered in `localStorage`, and only while it differs from the system's: choosing the theme
 * the system already asks for forgets the choice, so the application follows the system again.
 * Where storage is blocked -- a privacy setting, a sandboxed frame -- a choice lasts as long as
 * the page.
 *
 * There is no provider. The state is the document's, so the header's switch and the start-up
 * share it without a context, and a test that renders the header needs no extra wrapper.
 */

export type Theme = 'light' | 'dark'

/** The key `public/theme-init.js` reads. */
export const THEME_STORAGE_KEY = 'hotel-intel.theme'

const DARK_QUERY = '(prefers-color-scheme: dark)'

/** A choice storage refused, kept for the life of the page. */
let unstoredChoice: Theme | null = null

const listeners = new Set<() => void>()

function isTheme(value: unknown): value is Theme {
  return value === 'light' || value === 'dark'
}

/** The user's standing choice, or null while the system decides. */
function readChoice(): Theme | null {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY)
    return isTheme(stored) ? stored : unstoredChoice
  } catch {
    return unstoredChoice
  }
}

/** Remember `choice`, or forget the standing one when it is null. */
function writeChoice(choice: Theme | null): void {
  try {
    if (choice === null) {
      window.localStorage.removeItem(THEME_STORAGE_KEY)
    } else {
      window.localStorage.setItem(THEME_STORAGE_KEY, choice)
    }
    unstoredChoice = null
  } catch {
    unstoredChoice = choice
  }
}

/** The theme the system asks for; light where it cannot say. */
function systemTheme(): Theme {
  return typeof window.matchMedia === 'function' && window.matchMedia(DARK_QUERY).matches
    ? 'dark'
    : 'light'
}

/** The theme the document shows. */
export function getTheme(): Theme {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'
}

/**
 * Show `theme`, every colour in the same frame.
 *
 * `base.css` turns transitions off while `data-theme-switching` is set. Reading layout makes the
 * browser apply the new colours there and then, with transitions off; the attribute goes on the
 * next task, after the switch is drawn. Without it, the few elements that ease their colours on
 * hover would trail the rest of the page by a beat.
 */
function apply(theme: Theme): void {
  const root = document.documentElement
  if (root.getAttribute('data-theme') === theme) {
    return
  }
  root.setAttribute('data-theme-switching', '')
  root.setAttribute('data-theme', theme)
  void root.offsetHeight
  window.setTimeout(() => {
    root.removeAttribute('data-theme-switching')
  }, 0)
  for (const listener of listeners) {
    listener()
  }
}

/** Choose `theme`: show it, and remember it while it differs from the system's. */
export function setTheme(theme: Theme): void {
  writeChoice(theme === systemTheme() ? null : theme)
  apply(theme)
}

/**
 * Show the theme the rule asks for, and keep showing it: when the system's preference changes
 * while no choice stands, and when another tab of the application makes or forgets a choice.
 *
 * Called once, before the first render. Returns the function that stops listening.
 */
export function initTheme(): () => void {
  const resolve = () => {
    apply(readChoice() ?? systemTheme())
  }
  const onStorage = (event: StorageEvent) => {
    // A null key is `localStorage.clear()` in another tab.
    if (event.key === null || event.key === THEME_STORAGE_KEY) {
      resolve()
    }
  }
  const media = typeof window.matchMedia === 'function' ? window.matchMedia(DARK_QUERY) : null

  resolve()
  media?.addEventListener('change', resolve)
  window.addEventListener('storage', onStorage)
  return () => {
    media?.removeEventListener('change', resolve)
    window.removeEventListener('storage', onStorage)
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/** The theme the document shows, re-rendering whatever reads it when it changes. */
export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, getTheme)
}
