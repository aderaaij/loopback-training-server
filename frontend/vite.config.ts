import { readFileSync } from 'node:fs'
import { type Plugin, defineConfig } from 'vite'
import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'

/**
 * Puts src/boot/theme.js in the page's head as a plain script, which the
 * browser runs before it draws anything; Vite itself only bundles modules,
 * and those run after. In a build it goes under assets/ with a hash in its
 * name, so the server lets browsers keep it for good and an upgrade never
 * meets an old copy (backend/app/main.py).
 */
function themeBeforePaint(): Plugin {
  const path = 'src/boot/theme.js'
  let building = false
  return {
    name: 'theme-before-paint',
    configResolved(config) {
      building = config.command === 'build'
    },
    buildStart() {
      if (building) this.emitFile({ type: 'asset', name: 'theme.js', source: readFileSync(path, 'utf8') })
    },
    transformIndexHtml: {
      order: 'post',
      handler(_html, { bundle }) {
        const built = Object.values(bundle ?? {}).find((file) => file.type === 'asset' && file.names.includes('theme.js'))
        if (building && !built) throw new Error('the build has no theme.js')
        return [{ tag: 'script', attrs: { src: `/${built?.fileName ?? path}` }, injectTo: 'head' }]
      },
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [themeBeforePaint(), react(), babel({ presets: [reactCompilerPreset()] })],
  server: {
    proxy: {
      '/api': 'http://localhost:8001',
      // The coach endpoint and the OAuth endpoints an assistant calls. Not
      // all of /oauth: the approval page (/oauth/consent) is this app's own.
      '/mcp': 'http://localhost:8001',
      '/oauth/authorize': 'http://localhost:8001',
      '/oauth/token': 'http://localhost:8001',
      '/.well-known': 'http://localhost:8001',
    },
  },
})
