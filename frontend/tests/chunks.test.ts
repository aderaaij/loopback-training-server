/*
 * lib/chunks.ts: a file that is gone after an upgrade reloads the page once,
 * and anything else that goes wrong does not reload it at all.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

const page = (entry: string) =>
  `<!doctype html><html><head><script type="module" crossorigin src="/assets/${entry}.js"></script></head></html>`

// A tab: the build it runs, what the server has now, and what survives a reload.
let running = 'index-A'
let server: () => Promise<Response>
let reloads = 0
const kept = new Map<string, string>()

const browser = {
  document: { querySelector: () => ({ getAttribute: () => `/assets/${running}.js` }) },
  window: { location: { reload: () => void reloads++ } },
  sessionStorage: {
    getItem: (key: string) => kept.get(key) ?? null,
    setItem: (key: string, value: string) => void kept.set(key, value),
  },
  fetch: () => server(),
}
for (const [name, value] of Object.entries(browser)) {
  Object.defineProperty(globalThis, name, { value, configurable: true })
}

const serving = (entry: string) => async () => new Response(page(entry))
const gone = async () => {
  throw new TypeError('Failed to fetch dynamically imported module')
}

type Chunks = typeof import('../src/lib/chunks')
let visit = 0
/** The page as it is after opening or reloading it: a fresh copy of the module. */
async function open(build: string): Promise<Chunks> {
  running = build
  return import(`../src/lib/chunks.ts?visit=${visit++}`)
}

/** What became of a load: its error, or 'waiting' when the page is being left. */
async function outcome(chunks: Chunks, load: () => Promise<unknown> = gone): Promise<unknown> {
  const waiting = new Promise((resolve) => setTimeout(resolve, 20, 'waiting'))
  return Promise.race([chunks.loadChunk(load).catch((error) => error), waiting])
}

beforeEach(() => {
  reloads = 0
  kept.clear()
  server = serving('index-A')
})

test('what loads is handed on', async () => {
  const chunks = await open('index-A')
  assert.equal(await chunks.loadChunk(async () => 'the screen'), 'the screen')
})

test('after an upgrade the page reloads, once for everything that is missing', async () => {
  const chunks = await open('index-A')
  server = serving('index-B')
  assert.deepEqual(await Promise.all([outcome(chunks), outcome(chunks)]), ['waiting', 'waiting'])
  assert.equal(reloads, 1)
})

test('without an upgrade it is an error and no reload', async () => {
  const chunks = await open('index-A')
  assert.ok((await outcome(chunks)) instanceof chunks.ChunkError)
  assert.equal(reloads, 0)
})

test('without a network, or with a server that is down, it is an error and no reload', async () => {
  const chunks = await open('index-A')
  server = gone
  assert.ok((await outcome(chunks)) instanceof chunks.ChunkError)
  server = async () => new Response(page('index-B'), { status: 502 })
  assert.ok((await outcome(chunks)) instanceof chunks.ChunkError)
  assert.equal(reloads, 0)
})

test('a reload that brings the old page back is not tried again', async () => {
  server = serving('index-B')
  await outcome(await open('index-A'))
  const again = await open('index-A')
  assert.ok((await outcome(again)) instanceof again.ChunkError)
  assert.equal(reloads, 1)
})

test('two servers with different builds behind one address do not send it in circles', async () => {
  server = serving('index-B')
  await outcome(await open('index-A'))
  server = serving('index-A')
  await outcome(await open('index-B'))
  server = serving('index-B')
  const last = await open('index-A')
  assert.ok((await outcome(last)) instanceof last.ChunkError)
  assert.equal(reloads, 2)
})

test('a browser that keeps nothing gets no reload, since it could not be told apart from the last', async () => {
  const chunks = await open('index-A')
  server = serving('index-B')
  const setItem = browser.sessionStorage.setItem
  browser.sessionStorage.setItem = () => {
    throw new Error('storage is blocked')
  }
  try {
    assert.ok((await outcome(chunks)) instanceof chunks.ChunkError)
    assert.equal(reloads, 0)
  } finally {
    browser.sessionStorage.setItem = setItem
  }
})
