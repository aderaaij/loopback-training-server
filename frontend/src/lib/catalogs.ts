import { loadChunk } from './chunks'
import type { Catalog } from './i18n'

/**
 * The translations, each fetched when its language is first used: together
 * they are a quarter of the dashboard, and a browser needs one at most.
 */
const LOADERS = {
  'es-ES': () => import('./locales/es-ES').then((m) => m.esES),
  nl: () => import('./locales/nl').then((m) => m.nl),
  'pt-PT': () => import('./locales/pt-PT').then((m) => m.ptPT),
} satisfies Record<string, () => Promise<Catalog>>

export type Translated = keyof typeof LOADERS
export const TRANSLATED = Object.keys(LOADERS) as Translated[]

/** The ones that have arrived. The tests start with all of them (tests/resolve.mjs). */
export const catalogs = new Map<string, Catalog>()

export async function loadCatalog(language: Translated): Promise<void> {
  if (!catalogs.has(language)) catalogs.set(language, await loadChunk(LOADERS[language]))
}
