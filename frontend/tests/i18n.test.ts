/*
 * The translation layer's logic (lib/i18n.ts), with catalogs made up here so
 * the tests do not depend on what a translation says today. How the dashboard
 * picks and keeps its language is in language.test.ts.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { type Catalog, interpolate, pickLanguage, translate, translatePlural } from '../src/lib/i18n.ts'

const dutch: Catalog = {
  strings: {
    'Sign in': 'Inloggen',
    'Last synced {when}': 'Laatst bijgewerkt {when}',
    '{done} of {total} done': '{total} gepland, {done} gedaan',
    Run: 'Hardlopen',
  },
  contexts: {
    verb: { Run: 'Uitvoeren' },
  },
  plurals: {
    '{n} workout': { one: '{n} training', other: '{n} trainingen' },
    '{n} run in {place}': { one: '{n} loop in {place}', other: '{n} lopen in {place}' },
  },
}

// ── placeholders ──

test('a placeholder is filled from the values given', () => {
  assert.equal(interpolate('Last synced {when}', { when: '5m ago' }), 'Last synced 5m ago')
  assert.equal(interpolate('{done} of {total} done', { done: 3, total: 5 }), '3 of 5 done')
  assert.equal(interpolate('{n} + {n}', { n: 2 }), '2 + 2')
  assert.equal(interpolate('Week {n}', { n: 0 }), 'Week 0')
})

test('a placeholder without a value stays as written', () => {
  assert.equal(interpolate('Hello {name}', {}), 'Hello {name}')
  assert.equal(interpolate('Hello {name}', { other: 'x' }), 'Hello {name}')
  assert.equal(interpolate('Hello {name}'), 'Hello {name}')
  // Not filled with something every object happens to have.
  assert.equal(interpolate('{toString} {constructor}', {}), '{toString} {constructor}')
})

test('a value is put in as it is, braces and all', () => {
  assert.equal(interpolate('Plan: {name}', { name: '{n} weeks', n: 8 }), 'Plan: {n} weeks')
  assert.equal(interpolate('Plan: {name}', { name: '$& $1' }), 'Plan: $& $1')
})

// ── one text ──

test('a text the catalog has is translated', () => {
  assert.equal(translate(dutch, 'Sign in'), 'Inloggen')
})

test('a text the catalog does not have shows in English', () => {
  assert.equal(translate(dutch, 'Daily steps'), 'Daily steps')
  assert.equal(translate(dutch, 'Synced {n} days ago', { n: 3 }), 'Synced 3 days ago')
  // Nor does it find what every object has.
  assert.equal(translate(dutch, 'constructor'), 'constructor')
  assert.equal(translate(dutch, 'toString'), 'toString')
})

test('English has no catalog and shows as written', () => {
  assert.equal(translate(null, 'Sign in'), 'Sign in')
  assert.equal(translate(null, 'Last synced {when}', { when: 'now' }), 'Last synced now')
})

test('placeholders are filled in the translation, in its own word order', () => {
  assert.equal(translate(dutch, 'Last synced {when}', { when: 'nu' }), 'Laatst bijgewerkt nu')
  assert.equal(translate(dutch, '{done} of {total} done', { done: 3, total: 5 }), '5 gepland, 3 gedaan')
})

test('a context picks the translation that fits the place', () => {
  assert.equal(translate(dutch, 'Run'), 'Hardlopen')
  assert.equal(translate(dutch, 'Run', undefined, 'verb'), 'Uitvoeren')
})

test('a context the catalog does not have falls back to the plain translation, then to English', () => {
  assert.equal(translate(dutch, 'Run', undefined, 'heading'), 'Hardlopen')
  assert.equal(translate(dutch, 'Sign in', undefined, 'verb'), 'Inloggen')
  assert.equal(translate(dutch, 'Walk', undefined, 'verb'), 'Walk')
  assert.equal(translate(null, 'Run', undefined, 'verb'), 'Run')
})

// ── counted text ──

test('English counts one and anything else', () => {
  const count = (n: number) => translatePlural(null, 'en-US', '{n} workout', '{n} workouts', n)
  assert.equal(count(1), '1 workout')
  assert.equal(count(2), '2 workouts')
  assert.equal(count(0), '0 workouts')
  assert.equal(count(1.5), '1.5 workouts')
  assert.equal(count(21), '21 workouts')
})

test('a translated count takes the form its language asks for', () => {
  const count = (n: number) => translatePlural(dutch, 'nl-NL', '{n} workout', '{n} workouts', n)
  assert.equal(count(1), '1 training')
  assert.equal(count(2), '2 trainingen')
  assert.equal(count(0), '0 trainingen')
})

test('a counted text takes other values next to the count', () => {
  assert.equal(
    translatePlural(dutch, 'nl-NL', '{n} run in {place}', '{n} runs in {place}', 3, { place: 'Lisboa' }),
    '3 lopen in Lisboa',
  )
  assert.equal(translatePlural(null, 'en-US', '{n} run in {place}', '{n} runs in {place}', 1, { place: 'Porto' }), '1 run in Porto')
  // The count is the count, whatever else was passed under its name.
  assert.equal(translatePlural(null, 'en-US', '{n} workout', '{n} workouts', 2, { n: 99 }), '2 workouts')
})

test('a language where zero is singular says so', () => {
  const french: Catalog = { strings: {}, plurals: { '{n} workout': { one: '{n} séance', other: '{n} séances' } } }
  const count = (n: number) => translatePlural(french, 'fr-FR', '{n} workout', '{n} workouts', n)
  assert.equal(count(0), '0 séance')
  assert.equal(count(1), '1 séance')
  assert.equal(count(2), '2 séances')
})

test('a language with more than two forms uses each of them', () => {
  const polish: Catalog = {
    strings: {},
    plurals: { '{n} workout': { one: '{n} trening', few: '{n} treningi', many: '{n} treningów', other: '{n} treningu' } },
  }
  const count = (n: number) => translatePlural(polish, 'pl-PL', '{n} workout', '{n} workouts', n)
  assert.equal(count(1), '1 trening')
  assert.equal(count(2), '2 treningi')
  assert.equal(count(4), '4 treningi')
  assert.equal(count(5), '5 treningów')
  assert.equal(count(12), '12 treningów')
  assert.equal(count(22), '22 treningi')
  assert.equal(count(0), '0 treningów')
  assert.equal(count(1.5), '1.5 treningu')
})

test('a language without plural forms uses the one it has', () => {
  const japanese: Catalog = { strings: {}, plurals: { '{n} workout': { other: 'ワークアウト{n}件' } } }
  const count = (n: number) => translatePlural(japanese, 'ja-JP', '{n} workout', '{n} workouts', n)
  assert.equal(count(1), 'ワークアウト1件')
  assert.equal(count(7), 'ワークアウト7件')
})

test('a form the catalog leaves out falls back to "other"', () => {
  // Portuguese asks for "many" at a million; a catalog with two forms still answers.
  const portuguese: Catalog = { strings: {}, plurals: { '{n} step': { one: '{n} passo', other: '{n} passos' } } }
  const count = (n: number) => translatePlural(portuguese, 'pt-PT', '{n} step', '{n} steps', n)
  assert.equal(count(1), '1 passo')
  assert.equal(count(2), '2 passos')
  assert.equal(count(1_000_000), '1000000 passos')
  const polish: Catalog = { strings: {}, plurals: { '{n} workout': { one: '{n} trening', other: '{n} treningu' } } }
  assert.equal(translatePlural(polish, 'pl-PL', '{n} workout', '{n} workouts', 3), '3 treningu')
})

test('a counted text without a translation is counted the English way', () => {
  // French would call zero singular: "0 workout". The text is English, so English decides.
  const french: Catalog = { strings: {} }
  const count = (n: number) => translatePlural(french, 'fr-FR', '{n} workout', '{n} workouts', n)
  assert.equal(count(0), '0 workouts')
  assert.equal(count(1), '1 workout')
  assert.equal(count(2), '2 workouts')
  // Also when the catalog counts other things.
  assert.equal(translatePlural(dutch, 'nl-NL', '{n} shoe', '{n} shoes', 2), '2 shoes')
})

// ── which language ──

const AVAILABLE = ['en', 'nl', 'pt-PT'] as const

test('the browser language is used when the dashboard has it', () => {
  assert.equal(pickLanguage(['nl'], AVAILABLE, 'en'), 'nl')
  assert.equal(pickLanguage(['pt-PT'], AVAILABLE, 'en'), 'pt-PT')
  assert.equal(pickLanguage(['PT-pt'], AVAILABLE, 'en'), 'pt-PT')
})

test('another region of a language the dashboard has gets that language', () => {
  assert.equal(pickLanguage(['pt-BR'], AVAILABLE, 'en'), 'pt-PT')
  assert.equal(pickLanguage(['pt'], AVAILABLE, 'en'), 'pt-PT')
  assert.equal(pickLanguage(['nl-BE'], AVAILABLE, 'en'), 'nl')
  assert.equal(pickLanguage(['en-GB'], AVAILABLE, 'nl'), 'en')
})

test('the first language in the browser list that the dashboard has wins', () => {
  assert.equal(pickLanguage(['en-GB', 'pt-PT'], AVAILABLE, 'nl'), 'en')
  assert.equal(pickLanguage(['fr-FR', 'pt-BR', 'nl'], AVAILABLE, 'en'), 'pt-PT')
  assert.equal(pickLanguage(['de', 'nl-NL', 'en'], AVAILABLE, 'en'), 'nl')
})

test('a browser with no language the dashboard has gets the fallback', () => {
  assert.equal(pickLanguage(['fr-FR', 'de'], AVAILABLE, 'en'), 'en')
  assert.equal(pickLanguage([], AVAILABLE, 'en'), 'en')
  // "ptx" is not Portuguese.
  assert.equal(pickLanguage(['ptx'], AVAILABLE, 'en'), 'en')
})
