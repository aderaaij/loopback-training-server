/*
 * A language whose catalog has not arrived yet (lib/language.ts). The other
 * tests start with every catalog there; this one takes them away first.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { catalogs } from '../src/lib/catalogs.ts'
import { currentLocale, setLanguageChoice, t } from '../src/lib/language.ts'
import { nl } from '../src/lib/locales/nl.ts'

const arrived = () => new Promise((resolve) => setTimeout(resolve, 50))

beforeEach(() => {
  setLanguageChoice('en')
  catalogs.clear()
})

test('the old language stays until the new one is there, numbers and dates included', async () => {
  setLanguageChoice('nl')
  assert.equal(t('Sign in'), 'Sign in')
  assert.equal(currentLocale(), 'en-US')
  await arrived()
  assert.equal(t('Sign in'), nl.strings['Sign in'])
  assert.equal(currentLocale(), 'nl-NL')
})

test('of two languages picked in a row the last one wins', async () => {
  setLanguageChoice('nl')
  setLanguageChoice('en')
  await arrived()
  assert.equal(currentLocale(), 'en-US')
  setLanguageChoice('nl')
  setLanguageChoice('pt-PT')
  await arrived()
  assert.equal(currentLocale(), 'pt-PT')
})
