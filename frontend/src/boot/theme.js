// Puts this browser's theme on the page before anything is drawn, so a light
// page does not start out dark. A file of its own because the server's
// Content-Security-Policy runs no inline script; vite.config.ts puts it in the
// head. It reads what lib/appearance.ts stores, by the same rules, and
// tests/appearance.test.ts holds the two, and these page colours, together.
;(function () {
  var pages = {
    dark: {
      loopback: '#0c0a09',
      wildRose: '#110a0c',
      sea: '#040c14',
      dusk: '#0d071a',
      volt: '#090b08',
      ink: '#000000',
    },
    light: {
      loopback: '#f9f3ea',
      wildRose: '#f9ede9',
      sea: '#e5f1f9',
      dusk: '#f2ecf9',
      volt: '#eef1e4',
      ink: '#f2f2f2',
    },
  }
  var theme, mode
  try {
    theme = localStorage.getItem('loopback.theme')
    mode = localStorage.getItem('loopback.themeMode')
  } catch {
    // Storage is blocked: the default.
  }
  if (!Object.hasOwn(pages.dark, theme)) theme = 'loopback'
  if (mode === 'system') mode = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  if (mode !== 'light') mode = 'dark'
  document.documentElement.dataset.theme = theme
  document.documentElement.dataset.mode = mode
  document.querySelector('meta[name="theme-color"]').content = pages[mode][theme]
})()
