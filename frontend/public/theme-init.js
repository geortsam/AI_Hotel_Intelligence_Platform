/*
 * The colour theme, set before the first paint (2026-12-18).
 *
 * A classic script loaded from <head> without `defer` or `async`, so it runs before the body is
 * drawn and no page is shown in one theme and repainted in the other. A file rather than inline
 * text, because the content security policy runs scripts from this origin only
 * (`script-src 'self'`). The rule is `src/lib/theme.ts`'s, which keeps the theme afterwards: a
 * stored choice when there is one, otherwise the system's preference, otherwise light.
 */
;(function () {
  var theme = null
  try {
    theme = window.localStorage.getItem('hotel-intel.theme')
  } catch (error) {
    theme = null
  }
  if (theme !== 'light' && theme !== 'dark') {
    theme =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light'
  }
  document.documentElement.setAttribute('data-theme', theme)
})()
