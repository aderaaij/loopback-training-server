#!/usr/bin/env node
/**
 * The last step of `npm run build`: puts a Brotli and a gzip copy next to each
 * text file of the build (app.js.br and app.js.gz next to app.js). The server
 * sends the one a browser takes (backend/app/compression.py), so the work is
 * done here once, at the highest level, and not for every visitor. Browsers
 * ask for Brotli over https only, which is why there are two.
 *
 * Fonts and images are compressed already and are left alone.
 */
import { readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { brotliCompressSync, constants, gzipSync } from 'node:zlib'

const dist = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist')
const total = { files: 0, plain: 0, br: 0, gz: 0 }

for (const entry of readdirSync(dist, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile() || !/\.(js|css|html|svg|json|webmanifest)$/.test(entry.name)) continue
  const path = join(entry.parentPath, entry.name)
  const plain = readFileSync(path)
  const br = brotliCompressSync(plain, { params: { [constants.BROTLI_PARAM_SIZE_HINT]: plain.length } })
  const gz = gzipSync(plain, { level: 9 })
  // A file of a few hundred bytes gains nothing.
  if (gz.length > plain.length - 200) continue
  writeFileSync(`${path}.br`, br)
  writeFileSync(`${path}.gz`, gz)
  total.files += 1
  total.plain += plain.length
  total.br += br.length
  total.gz += gz.length
}

const kB = (bytes) => `${Math.round(bytes / 1000)} kB`
console.log(`compressed ${total.files} files: ${kB(total.plain)} -> ${kB(total.br)} (br), ${kB(total.gz)} (gzip)`)
