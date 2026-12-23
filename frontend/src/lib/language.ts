import { Fragment, type ReactNode, createElement, useSyncExternalStore } from 'react'
import { catalogs, loadCatalog } from './catalogs'
import { type Params, pickLanguage, translate, translateParts, translatePlural } from './i18n'

/**
 * The dashboard's language, and `t()`.
 *
 * It follows the browser (`navigator.languages`, first one we have), with an
 * override in Settings. Unlike units and week start, the choice belongs to the
 * browser and not the account: the phone follows iOS, and the sign-in and join
 * screens show before there is an account. So it lives in localStorage only,
 * and signing out leaves it alone.
 *
 * `t()` is a plain function reading the current language, not a hook, so it
 * can be called anywhere during render. Two things follow from that:
 *   - call it while rendering (or in a handler), never at module scope: a
 *     label built when the file loads keeps the language it loaded in;
 *   - nothing re-renders on its own when the language changes, and the React
 *     Compiler would keep what it memoized anyway, so App.tsx remounts the
 *     screens by keying them on the language.
 *
 * A language is in use from the moment its catalog is there, never before, so
 * no text shows in English on its way to another language: main.tsx draws
 * nothing until `languageReady`, and after a change in Settings the screens
 * keep the old language until the new one has arrived.
 *
 * Adding a language: a catalog in `locales/`, an entry in LANGUAGES, LOCALES
 * and LANGUAGE_NAMES here, and in LOADERS in catalogs.ts.
 */
export const LANGUAGES = ['en', 'es-ES', 'nl', 'pt-PT'] as const
export type Language = (typeof LANGUAGES)[number]

/** What Settings offers: follow the browser, or one language. */
export const LANGUAGE_CHOICES = ['auto', ...LANGUAGES] as const
export type LanguageChoice = (typeof LANGUAGE_CHOICES)[number]

/** Each language under its own name, never translated. */
export const LANGUAGE_NAMES: Record<Language, string> = {
  en: 'English',
  'es-ES': 'Español',
  nl: 'Nederlands',
  'pt-PT': 'Português',
}

/** The locale `Intl` formats numbers, month and weekday names with. */
const LOCALES: Record<Language, string> = { en: 'en-US', 'es-ES': 'es-ES', nl: 'nl-NL', 'pt-PT': 'pt-PT' }

const KEY = 'loopback.language'

const isLanguage = (value: unknown): value is Language => LANGUAGES.includes(value as Language)

// Only set when localStorage is unavailable, so the picker still works for the session.
let fallback: Language | null = null

function readChoice(): LanguageChoice {
  if (fallback) return fallback
  try {
    const value = localStorage.getItem(KEY)
    if (isLanguage(value)) return value
  } catch {
    // storage blocked (private mode, etc.): follow the browser
  }
  return 'auto'
}

function browserLanguage(): Language {
  const preferred = typeof navigator === 'undefined' ? [] : (navigator.languages ?? [navigator.language])
  return pickLanguage(preferred, LANGUAGES, 'en')
}

let choice: LanguageChoice = readChoice()
let language: Language = 'en'
const listeners = new Set<() => void>()

const wanted = (): Language => (choice === 'auto' ? browserLanguage() : choice)

function switchTo(next: Language) {
  language = next
  if (typeof document !== 'undefined') document.documentElement.lang = language
}

/** Resolves once the language is in use, or its catalog could not be had. */
async function apply(): Promise<void> {
  choice = readChoice()
  const next = wanted()
  if (next !== 'en' && !catalogs.has(next)) {
    listeners.forEach((fn) => fn())
    try {
      await loadCatalog(next)
    } catch {
      return // the language there is stays
    }
    // Another one may have been picked while this one was on its way.
    if (wanted() !== next) return
  }
  switchTo(next)
  listeners.forEach((fn) => fn())
}

/** The language of the first screen. English when its catalog cannot be had. */
export const languageReady: Promise<void> = apply()

if (typeof window !== 'undefined') {
  // Another tab changing the choice, or the browser's own language list changing.
  window.addEventListener('storage', (e) => {
    if (e.key === KEY || e.key === null) void apply()
  })
  window.addEventListener('languagechange', () => void apply())
}

function subscribe(fn: () => void): () => void {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export function setLanguageChoice(value: LanguageChoice) {
  try {
    if (value === 'auto') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, value)
    fallback = null
  } catch {
    fallback = value === 'auto' ? null : value
  }
  void apply()
}

/** The language in use; App.tsx keys the screens on it. */
export function useLanguage(): Language {
  return useSyncExternalStore(subscribe, () => language)
}

/** What was picked in Settings ('auto' when nothing was). */
export function useLanguageChoice(): LanguageChoice {
  return useSyncExternalStore(subscribe, () => choice)
}

/** The `Intl` locale of the language in use, for lib/format.ts. */
export function currentLocale(): string {
  return LOCALES[language]
}

/**
 * `text` in the language in use. `{name}` is filled from `params`; `context`
 * tells two uses of the same English text apart when they translate differently.
 */
export function t(text: string, params?: Params, context?: string): string {
  return translate(catalogs.get(language) ?? null, text, params, context)
}

/** Counted text: `tn('{n} workout', '{n} workouts', n)`. */
export function tn(one: string, other: string, n: number, params?: Params): string {
  return translatePlural(catalogs.get(language) ?? null, LOCALES[language], one, other, n, params)
}

/**
 * A sentence with an element inside it, kept whole so a translation can move
 * the words around the element:
 * `tx('Use <b>Connect</b> instead', { b: (text) => <strong>{text}</strong> })`.
 */
export function tx(
  text: string,
  tags: Record<string, (text: string) => ReactNode>,
  params?: Params,
  context?: string,
): ReactNode {
  return translateParts(catalogs.get(language) ?? null, text, params, context).map((part, i) =>
    createElement(Fragment, { key: i }, typeof part === 'string' ? part : (tags[part.tag]?.(part.text) ?? part.text)),
  )
}
