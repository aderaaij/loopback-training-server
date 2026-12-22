/**
 * Lets Node run the dashboard's helpers as they are written.
 *
 * The source imports its neighbours the way Vite and TypeScript read them,
 * without an extension (`from './language'`). Node strips the types from a
 * `.ts` file by itself but looks for exactly the file named, so this adds the
 * one step it is missing: a relative import that is not found is tried again
 * with `.ts`. Loaded by `npm test` through `--import`.
 *
 * It also has every translation there before a test starts. In the browser a
 * language arrives a moment after it is picked; here `setLanguageChoice('nl')`
 * takes effect at once, and a test can read the text on its next line.
 */
import { registerHooks } from 'node:module'

registerHooks({
  resolve(specifier, context, nextResolve) {
    try {
      return nextResolve(specifier, context)
    } catch (error) {
      if (error?.code !== 'ERR_MODULE_NOT_FOUND' || !/^\.{1,2}\//.test(specifier)) throw error
      return nextResolve(`${specifier}.ts`, context)
    }
  },
})

const { TRANSLATED, loadCatalog } = await import('../src/lib/catalogs.ts')
await Promise.all(TRANSLATED.map(loadCatalog))
