/*
 * Every catalog in lib/locales, checked for the mistakes that reach the
 * screen: a `{placeholder}` lost or misspelled in translation shows as
 * "{nmae}" or drops a number, and a plural form the language never asks for
 * is never shown. Nothing here judges the wording.
 */
import assert from 'node:assert/strict'
import { readdirSync } from 'node:fs'
import { test } from 'node:test'
import type { Catalog } from '../src/lib/i18n.ts'
import { LANGUAGES } from '../src/lib/language.ts'

const localesDir = new URL('../src/lib/locales/', import.meta.url)

/** language tag → catalog, the tag being the file's name. */
const catalogs = new Map<string, Catalog>()
for (const file of readdirSync(localesDir).filter((name) => name.endsWith('.ts')).sort()) {
  const module: Record<string, unknown> = await import(new URL(file, localesDir).href)
  const catalog = Object.values(module).find((value) => typeof value === 'object' && value !== null && 'strings' in value)
  assert.ok(catalog, `${file} exports no catalog`)
  catalogs.set(file.replace(/\.ts$/, ''), catalog as Catalog)
}

const placeholders = (text: string) => [...new Set(text.match(/\{\w+\}/g) ?? [])].sort()

test('every language but English has a catalog, and every catalog a language', () => {
  assert.deepEqual([...catalogs.keys()].sort(), LANGUAGES.filter((language) => language !== 'en').sort())
})

test('a translation keeps the placeholders of its English text', () => {
  const wrong: string[] = []
  const check = (language: string, english: string, translation: string) => {
    if (placeholders(english).join() !== placeholders(translation).join()) wrong.push(`${language}: ${english} → ${translation}`)
  }
  for (const [language, catalog] of catalogs) {
    for (const [english, translation] of Object.entries(catalog.strings)) check(language, english, translation)
    for (const texts of Object.values(catalog.contexts ?? {})) {
      for (const [english, translation] of Object.entries(texts)) check(language, english, translation)
    }
  }
  assert.deepEqual(wrong, [])
})

test('no translation is empty', () => {
  const empty: string[] = []
  for (const [language, catalog] of catalogs) {
    const texts = [catalog.strings, ...Object.values(catalog.contexts ?? {})]
    for (const [english, translation] of texts.flatMap((map) => Object.entries(map))) {
      if (!translation.trim()) empty.push(`${language}: ${english}`)
    }
    for (const [english, forms] of Object.entries(catalog.plurals ?? {})) {
      for (const [form, translation] of Object.entries(forms)) {
        if (!translation.trim()) empty.push(`${language}: ${english} (${form})`)
      }
    }
  }
  assert.deepEqual(empty, [])
})

test('counted text has the forms its language uses, "other" among them, and no placeholder the English lacks', () => {
  const wrong: string[] = []
  for (const [language, catalog] of catalogs) {
    const asked = new Intl.PluralRules(language).resolvedOptions().pluralCategories as string[]
    for (const [english, forms] of Object.entries(catalog.plurals ?? {})) {
      if (!forms.other) wrong.push(`${language}: ${english} has no "other" form`)
      for (const [form, translation] of Object.entries(forms)) {
        if (!asked.includes(form)) wrong.push(`${language}: ${english} has a "${form}" form, which ${language} never uses`)
        const known = new Set([...placeholders(english), '{n}'])
        for (const placeholder of placeholders(translation)) {
          if (!known.has(placeholder)) wrong.push(`${language}: ${english} (${form}) uses ${placeholder}`)
        }
      }
    }
  }
  assert.deepEqual(wrong, [])
})
