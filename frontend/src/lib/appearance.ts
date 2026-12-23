import { useSyncExternalStore } from 'react'

/**
 * The dashboard's colours: a theme, and light, dark or whatever the device is
 * set to. The themes, their names and the default are the phone app's.
 *
 * Like the language, the choice belongs to the browser and not the account:
 * the sign-in page has colours too, a phone and a desktop can want different
 * ones, and a read-only account can choose without saving anything. So it
 * lives in localStorage only, and signing out leaves it alone.
 *
 * The colours themselves are in styles/themes.css, picked by two attributes on
 * <html>. boot/theme.js has set them before this file loads; what this file
 * adds is every change after that. Components use the variables and have
 * nothing to redraw; only the map asks for the mode, for its tiles.
 */
export const THEMES = ['loopback', 'wildRose', 'sea', 'dusk', 'volt', 'ink'] as const
export type Theme = (typeof THEMES)[number]

export const MODES = ['system', 'light', 'dark'] as const
export type Mode = (typeof MODES)[number]

export interface Appearance {
  theme: Theme
  mode: Mode
  /** What the mode comes to on this device now. */
  shown: 'light' | 'dark'
}

const THEME_KEY = 'loopback.theme'
const MODE_KEY = 'loopback.themeMode'

// Only set when localStorage is unavailable, so the choice still works for the session.
let fallback: { theme: Theme; mode: Mode } | null = null

function stored<T extends string>(key: string, values: readonly T[], otherwise: T): T {
  try {
    const value = localStorage.getItem(key) as T | null
    if (value !== null && values.includes(value)) return value
  } catch {
    // storage blocked (private mode, etc.): the default
  }
  return otherwise
}

const deviceIsLight = typeof matchMedia === 'undefined' ? null : matchMedia('(prefers-color-scheme: light)')

function read(): Appearance {
  const { theme, mode } = fallback ?? {
    theme: stored(THEME_KEY, THEMES, 'loopback'),
    mode: stored(MODE_KEY, MODES, 'dark'),
  }
  return { theme, mode, shown: mode === 'system' ? (deviceIsLight?.matches ? 'light' : 'dark') : mode }
}

let current = read()
const listeners = new Set<() => void>()

function apply() {
  current = read()
  if (typeof document !== 'undefined') {
    const page = document.documentElement
    page.dataset.theme = current.theme
    page.dataset.mode = current.shown
    // The browser's own bars, where it colours them after the page.
    const bar = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
    if (bar) bar.content = getComputedStyle(page).getPropertyValue('--bg').trim()
  }
  listeners.forEach((fn) => fn())
}

if (typeof window !== 'undefined') {
  // Another tab changing the choice, or all of storage being cleared.
  window.addEventListener('storage', (e) => {
    if (e.key !== THEME_KEY && e.key !== MODE_KEY && e.key !== null) return
    fallback = null // storage works after all, and holds the newer choice
    apply()
  })
}
deviceIsLight?.addEventListener('change', apply)

export function setAppearance(choice: { theme?: Theme; mode?: Mode }) {
  const { theme, mode } = { ...current, ...choice }
  try {
    localStorage.setItem(THEME_KEY, theme)
    localStorage.setItem(MODE_KEY, mode)
    fallback = null
  } catch {
    fallback = { theme, mode }
  }
  apply()
}

function subscribe(fn: () => void): () => void {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export const currentAppearance = (): Appearance => current

export function useAppearance(): Appearance {
  return useSyncExternalStore(subscribe, currentAppearance)
}
