/**
 * The translation layer's logic, with no state and no imports, so it runs the
 * same in the browser and in `scripts/i18n-check.mjs`. `language.ts` holds the
 * chosen language and is what screens import.
 *
 * English is the source and the key: screens are written in English, wrapped
 * in `t()`, and a catalog maps that English text to another language. Text a
 * catalog does not have shows as written, so a feature can land in English
 * only and its translation can follow.
 */

/** One language: English text → translation. */
export interface Catalog {
  strings: Record<string, string>
  /**
   * For an English text that needs two translations depending on where it
   * stands: context → English text → translation. Looked up first when
   * `t()` is given a context, falling back to `strings`.
   */
  contexts?: Record<string, Record<string, string>>
  /**
   * Counted text, keyed by the English singular: the forms this language's
   * plural rules ask for. `other` is the one every language has.
   */
  plurals?: Record<string, Partial<Record<Intl.LDMLPluralRule, string>>>
}

export type Params = Record<string, string | number>

const own = <T>(map: Record<string, T> | undefined, key: string): T | undefined =>
  map && Object.hasOwn(map, key) ? map[key] : undefined

/** Fills `{name}` from params; a placeholder without a value stays as written. */
export function interpolate(text: string, params?: Params): string {
  if (!params) return text
  return text.replace(/\{(\w+)\}/g, (whole, name: string) =>
    Object.hasOwn(params, name) ? String(params[name]) : whole,
  )
}

/** `text` in the catalog's language, or as written when the catalog has none. */
export function translate(catalog: Catalog | null, text: string, params?: Params, context?: string): string {
  const found =
    (context ? own(own(catalog?.contexts, context), text) : undefined) ?? own(catalog?.strings, text) ?? text
  return interpolate(found, params)
}

/**
 * Splits text with marked parts, as `tx()` takes it: "Use <b>Connect</b>
 * instead" gives 'Use ', { tag: 'b', text: 'Connect' }, ' instead'. A
 * translation keeps the tags and moves them with the words they wrap.
 */
export function splitTags(text: string): (string | { tag: string; text: string })[] {
  const parts: (string | { tag: string; text: string })[] = []
  let last = 0
  for (const match of text.matchAll(/<(\w+)>(.*?)<\/\1>/g)) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    parts.push({ tag: match[1], text: match[2] })
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

/**
 * `text` translated and split at its tags, with the values filled in after
 * the split: a value that contains "<b>" stays text and is not read as a tag.
 */
export function translateParts(
  catalog: Catalog | null,
  text: string,
  params?: Params,
  context?: string,
): (string | { tag: string; text: string })[] {
  return splitTags(translate(catalog, text, undefined, context)).map((part) =>
    typeof part === 'string' ? interpolate(part, params) : { tag: part.tag, text: interpolate(part.text, params) },
  )
}

const pluralRules = new Map<string, Intl.PluralRules>()

/**
 * Counted text: `one` and `other` are the English forms, `{n}` is the count.
 * `locale` picks the plural rule; the catalog is keyed by `one`.
 */
export function translatePlural(
  catalog: Catalog | null,
  locale: string,
  one: string,
  other: string,
  n: number,
  params?: Params,
): string {
  const forms = own(catalog?.plurals, one)
  // Without a translation the text is English, so English decides the form:
  // the language's own rule would give "0 workout" where 0 is singular.
  const english = n === 1 ? one : other
  if (!forms) return interpolate(english, { ...params, n })
  let rules = pluralRules.get(locale)
  if (!rules) {
    rules = new Intl.PluralRules(locale)
    pluralRules.set(locale, rules)
  }
  return interpolate(forms[rules.select(n)] ?? forms.other ?? english, { ...params, n })
}

/**
 * The first of `preferred` (the browser's list, best first) that `available`
 * has: an exact match, or else the same language in another region, so
 * `pt-BR` gets `pt-PT` while there is no `pt-BR`. Order decides, not
 * closeness: `['en-GB', 'pt-PT']` is English.
 */
export function pickLanguage<T extends string>(preferred: readonly string[], available: readonly T[], fallback: T): T {
  const primary = (tag: string) => tag.toLowerCase().split('-')[0]
  for (const tag of preferred) {
    const exact = available.find((a) => a.toLowerCase() === tag.toLowerCase())
    if (exact) return exact
    const sameLanguage = available.find((a) => primary(a) === primary(tag))
    if (sameLanguage) return sameLanguage
  }
  return fallback
}
