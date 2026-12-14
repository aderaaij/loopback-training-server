#!/usr/bin/env node
/**
 * Compares the text the screens wrap in t() / tn() / tx() with each catalog in
 * src/lib/locales/, and lists:
 *   - text without a translation (it shows in English until it has one),
 *   - translations whose English is no longer in the code,
 *   - t() / tn() calls it cannot read, or that run when the file loads.
 *
 * Run by hand with `npm run i18n`; it is a report, not a CI gate, and exits 0
 * unless called with --strict. Needs Node 22.18 or newer (it imports the
 * catalogs, which are TypeScript).
 */
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, join, relative } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import ts from 'typescript'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const src = join(root, 'src')
const localesDir = join(src, 'lib', 'locales')

function sourceFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) return path === localesDir ? [] : sourceFiles(path)
    return /\.tsx?$/.test(entry.name) ? [path] : []
  })
}

/** A string literal's text, or null for anything built at run time. */
function literal(node) {
  return node && (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) ? node.text : null
}

function insideFunction(node) {
  for (let n = node.parent; n; n = n.parent) if (ts.isFunctionLike(n)) return true
  return false
}

const used = { strings: new Map(), contexts: new Map(), plurals: new Map() }
const problems = []

function note(map, key, where) {
  if (!map.has(key)) map.set(key, where)
}

for (const file of sourceFiles(src)) {
  const sf = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true)
  const visit = (node) => {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression)) {
      const name = node.expression.text
      if (name === 't' || name === 'tn' || name === 'tx') {
        const { line } = sf.getLineAndCharacterOfPosition(node.getStart())
        const where = `${relative(root, file)}:${line + 1}`
        const [first, second, third] = node.arguments
        if (!insideFunction(node)) problems.push(`${where}  ${name}() runs when the file loads; call it while rendering`)
        if (name !== 'tn') {
          // tx(text, tags, params, context) has its context one place later.
          const contextArg = name === 'tx' ? node.arguments[3] : third
          const text = literal(first)
          const context = contextArg ? literal(contextArg) : undefined
          if (text === null || context === null) problems.push(`${where}  ${name}() with text or context that is not a plain string`)
          else if (context) note(used.contexts, `${context}\u0000${text}`, where)
          else note(used.strings, text, where)
        } else {
          const one = literal(first)
          if (one === null || literal(second) === null) problems.push(`${where}  tn() with forms that are not plain strings`)
          else note(used.plurals, one, where)
        }
      }
    }
    ts.forEachChild(node, visit)
  }
  visit(sf)
}

let findings = problems.length
if (problems.length) {
  console.log(`Calls to look at (${problems.length}):`)
  for (const p of problems) console.log(`  ${p}`)
  console.log()
}

for (const file of readdirSync(localesDir).filter((f) => f.endsWith('.ts')).sort()) {
  const module = await import(pathToFileURL(join(localesDir, file)).href)
  const catalog = Object.values(module).find((value) => value && typeof value === 'object' && 'strings' in value)
  if (!catalog) {
    console.log(`${file}: no catalog exported`)
    findings++
    continue
  }
  const has = { strings: new Set(Object.keys(catalog.strings)), contexts: new Set(), plurals: new Set(Object.keys(catalog.plurals ?? {})) }
  for (const [context, texts] of Object.entries(catalog.contexts ?? {})) {
    for (const text of Object.keys(texts)) has.contexts.add(`${context}\u0000${text}`)
  }
  const show = (key) => JSON.stringify(key.includes('\u0000') ? key.split('\u0000').reverse().join('  [context: ') + ']' : key)
  const missing = []
  const unused = []
  for (const kind of ['strings', 'contexts', 'plurals']) {
    for (const [key, where] of used[kind]) {
      // A text with a context falls back to its plain translation.
      const covered = has[kind].has(key) || (kind === 'contexts' && has.strings.has(key.split('\u0000')[1]))
      if (!covered) missing.push(`${show(key)}  (${where})`)
    }
    for (const key of has[kind]) if (!used[kind].has(key)) unused.push(show(key))
  }
  // A translation keeps the {placeholders} and <tags> of its English text.
  const marks = (text) => (text.match(/\{\w+\}|<\/?\w+>/g) ?? []).sort().join(' ')
  const differs = []
  const compare = (english, translated) => {
    if (marks(english) !== marks(translated)) differs.push(`${JSON.stringify(english)}  →  ${JSON.stringify(translated)}`)
  }
  for (const [english, translated] of Object.entries(catalog.strings)) compare(english, translated)
  for (const texts of Object.values(catalog.contexts ?? {})) {
    for (const [english, translated] of Object.entries(texts)) compare(english, translated)
  }
  const total = used.strings.size + used.contexts.size + used.plurals.size
  console.log(`${file}: ${total - missing.length} of ${total} translated`)
  if (missing.length) console.log(`  Without a translation (${missing.length}):\n${missing.map((m) => `    ${m}`).join('\n')}`)
  if (unused.length) console.log(`  No longer in the code (${unused.length}):\n${unused.map((u) => `    ${u}`).join('\n')}`)
  if (differs.length) console.log(`  Placeholders or tags differ from the English (${differs.length}):\n${differs.map((d) => `    ${d}`).join('\n')}`)
  findings += missing.length + unused.length + differs.length
}

if (process.argv.includes('--strict') && findings) process.exit(1)
