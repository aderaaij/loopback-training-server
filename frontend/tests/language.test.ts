/*
 * How the dashboard picks its language and keeps the choice
 * (lib/language.ts), and `t()` / `tn()` as the screens call them. What a
 * translation says is the translator's: these tests read the expected text
 * from the catalog instead of repeating it.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { nl } from '../src/lib/locales/nl.ts'
import { ptPT } from '../src/lib/locales/pt-PT.ts'

const KEY = 'loopback.language'

// A browser's storage, language list and page, in place before language.ts
// loads: it reads them as the file loads.
const stored = new Map<string, string>()
let storageBlocked = false
const storage = (run: () => string | null | void) => {
  if (storageBlocked) throw new Error('storage is blocked')
  return run() ?? null
}
let browserLanguages = ['en-US']
const tab = new EventTarget()
const page = { documentElement: { lang: '' } }
const browser = {
  localStorage: {
    getItem: (key: string) => storage(() => stored.get(key)),
    setItem: (key: string, value: string) => storage(() => void stored.set(key, value)),
    removeItem: (key: string) => storage(() => void stored.delete(key)),
  },
  navigator: {
    get languages() {
      return browserLanguages
    },
  },
  window: tab,
  document: page,
}
for (const [name, value] of Object.entries(browser)) {
  Object.defineProperty(globalThis, name, { value, configurable: true })
}

/** What another tab's write to storage looks like from this one. */
function storageChanged(key: string | null) {
  tab.dispatchEvent(Object.assign(new Event('storage'), { key }))
}

// Dutch was picked on an earlier visit, in a browser set to English.
stored.set(KEY, 'nl')
const { LANGUAGES, LANGUAGE_NAMES, currentLocale, setLanguageChoice, t, tn } = await import('../src/lib/language.ts')

test('a language picked on an earlier visit is in use from the start', () => {
  assert.equal(currentLocale(), 'nl-NL')
  assert.equal(t('Sign in'), nl.strings['Sign in'])
  assert.equal(page.documentElement.lang, 'nl')
})

test('with nothing picked, the dashboard follows the browser', () => {
  browserLanguages = ['pt-PT', 'en']
  setLanguageChoice('auto')
  assert.equal(currentLocale(), 'pt-PT')
  assert.equal(t('Sign in'), ptPT.strings['Sign in'])
  // Brazilian Portuguese gets the Portuguese there is.
  browserLanguages = ['pt-BR']
  setLanguageChoice('auto')
  assert.equal(currentLocale(), 'pt-PT')
  browserLanguages = ['nl-BE', 'fr-BE']
  setLanguageChoice('auto')
  assert.equal(currentLocale(), 'nl-NL')
})

test('a browser in a language the dashboard does not have gets English', () => {
  browserLanguages = ['fr-FR', 'de-DE']
  setLanguageChoice('auto')
  assert.equal(currentLocale(), 'en-US')
  assert.equal(t('Sign in'), 'Sign in')
  // The first language wins, not the best translated one.
  browserLanguages = ['en-GB', 'pt-PT']
  setLanguageChoice('auto')
  assert.equal(t('Sign in'), 'Sign in')
})

test('a language picked in Settings beats the browser, and is kept in this browser', () => {
  browserLanguages = ['pt-PT']
  setLanguageChoice('nl')
  assert.equal(currentLocale(), 'nl-NL')
  assert.equal(stored.get(KEY), 'nl')
  setLanguageChoice('en')
  assert.equal(t('Sign in'), 'Sign in')
  assert.equal(stored.get(KEY), 'en')
})

test('going back to automatic forgets the pick and follows the browser again', () => {
  browserLanguages = ['pt-PT']
  setLanguageChoice('nl')
  setLanguageChoice('auto')
  assert.equal(stored.has(KEY), false)
  assert.equal(currentLocale(), 'pt-PT')
})

test('the page is marked with the language in use', () => {
  setLanguageChoice('pt-PT')
  assert.equal(page.documentElement.lang, 'pt-PT')
  setLanguageChoice('en')
  assert.equal(page.documentElement.lang, 'en')
})

test('a pick still holds for the visit when the browser blocks storage', () => {
  browserLanguages = ['en-US']
  setLanguageChoice('auto')
  storageBlocked = true
  try {
    setLanguageChoice('nl')
    assert.equal(currentLocale(), 'nl-NL')
    assert.equal(stored.has(KEY), false)
    setLanguageChoice('auto')
    assert.equal(currentLocale(), 'en-US')
  } finally {
    storageBlocked = false
  }
})

test('a pick made in another tab is followed here', () => {
  setLanguageChoice('en')
  stored.set(KEY, 'pt-PT')
  storageChanged(KEY)
  assert.equal(currentLocale(), 'pt-PT')
  // Storage cleared as a whole: back to the browser.
  browserLanguages = ['nl']
  stored.clear()
  storageChanged(null)
  assert.equal(currentLocale(), 'nl-NL')
})

test('another tab storing something else changes nothing here', () => {
  setLanguageChoice('en')
  stored.set(KEY, 'nl')
  storageChanged('loopback.units')
  assert.equal(currentLocale(), 'en-US')
})

test('a stored value that is no language of the dashboard is ignored', () => {
  browserLanguages = ['pt-PT']
  stored.set(KEY, 'tlh')
  storageChanged(KEY)
  assert.equal(currentLocale(), 'pt-PT')
})

test('the browser changing its own language list is followed while nothing is picked', () => {
  browserLanguages = ['en-US']
  setLanguageChoice('auto')
  browserLanguages = ['nl-NL']
  tab.dispatchEvent(new Event('languagechange'))
  assert.equal(currentLocale(), 'nl-NL')
  // With a pick made, the browser's list does not matter.
  setLanguageChoice('en')
  browserLanguages = ['pt-PT']
  tab.dispatchEvent(new Event('languagechange'))
  assert.equal(currentLocale(), 'en-US')
})

// ── t() and tn() ──

test('t() gives the text in the language in use', () => {
  setLanguageChoice('en')
  assert.equal(t('Sign in'), 'Sign in')
  setLanguageChoice('nl')
  assert.equal(t('Sign in'), nl.strings['Sign in'])
  assert.notEqual(t('Sign in'), 'Sign in')
  setLanguageChoice('pt-PT')
  assert.equal(t('Sign in'), ptPT.strings['Sign in'])
  assert.notEqual(t('Sign in'), nl.strings['Sign in'])
})

test('t() fills placeholders in the translation', () => {
  setLanguageChoice('en')
  assert.equal(t('{n}h ago', { n: 3 }), '3h ago')
  setLanguageChoice('nl')
  assert.equal(t('{n}h ago', { n: 3 }), nl.strings['{n}h ago'].replace('{n}', '3'))
  setLanguageChoice('pt-PT')
  assert.equal(t('{n}h ago', { n: 3 }), ptPT.strings['{n}h ago'].replace('{n}', '3'))
})

test('a text nobody has translated yet shows in English, placeholders filled', () => {
  for (const language of LANGUAGES) {
    setLanguageChoice(language)
    assert.equal(t('A text written for this test'), 'A text written for this test')
    assert.equal(t('Week {n} of {total}', { n: 2, total: 8 }), 'Week 2 of 8')
    assert.equal(t('A text written for this test', undefined, 'heading'), 'A text written for this test')
  }
})

test('tn() counts an untranslated text the English way in every language', () => {
  for (const language of LANGUAGES) {
    setLanguageChoice(language)
    assert.equal(tn('{n} thing for this test', '{n} things for this test', 0), '0 things for this test')
    assert.equal(tn('{n} thing for this test', '{n} things for this test', 1), '1 thing for this test')
    assert.equal(tn('{n} thing for this test', '{n} things for this test', 12), '12 things for this test')
  }
})

test('numbers and names are formatted for the language in use', () => {
  const locales = LANGUAGES.map((language) => {
    setLanguageChoice(language)
    return currentLocale()
  })
  assert.deepEqual(locales, ['en-US', 'es-ES', 'nl-NL', 'pt-PT'])
  // Each is a locale Intl knows, not one it quietly replaces.
  for (const locale of locales) assert.deepEqual(Intl.NumberFormat.supportedLocalesOf(locale), [locale])
})

test('every language is offered under a name of its own', () => {
  const names = LANGUAGES.map((language) => LANGUAGE_NAMES[language])
  assert.ok(names.every((name) => name.trim().length > 0))
  assert.equal(new Set(names).size, LANGUAGES.length)
  assert.equal(LANGUAGE_NAMES.en, 'English')
})
