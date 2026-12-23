/*
 * How the dashboard keeps the choice of a theme and of light or dark
 * (lib/appearance.ts), and that the script that runs before the page is drawn
 * (boot/theme.js) comes to the same answer.
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import vm from 'node:vm'
import { paletteOf } from './themeColors.ts'

const THEME = 'loopback.theme'
const MODE = 'loopback.themeMode'

// A browser's storage, page and device setting, in place before appearance.ts
// loads: it reads them as the file loads.
const stored = new Map<string, string>()
let storageBlocked = false
const storage = <T>(run: () => T): T => {
  if (storageBlocked) throw new Error('storage is blocked')
  return run()
}
const tab = new EventTarget()
const device = Object.assign(new EventTarget(), { matches: false })
const newPage = () => ({ dataset: { theme: 'loopback', mode: 'dark' }, bar: { content: '' } })
const page = newPage()
const browserWith = (target: typeof page) => ({
  localStorage: {
    getItem: (key: string) => storage(() => stored.get(key) ?? null),
    setItem: (key: string, value: string) => storage(() => void stored.set(key, value)),
  },
  matchMedia: () => device,
  document: { documentElement: target, querySelector: () => target.bar },
})
const browser = {
  ...browserWith(page),
  window: tab,
  getComputedStyle: (of: typeof page) => ({
    getPropertyValue: () => ` ${paletteOf(of.dataset.theme, of.dataset.mode).value('bg')}`,
  }),
}
for (const [name, value] of Object.entries(browser)) {
  Object.defineProperty(globalThis, name, { value, configurable: true })
}

/** What another tab's write to storage looks like from this one. */
function storageChanged(key: string | null) {
  tab.dispatchEvent(Object.assign(new Event('storage'), { key }))
}

function deviceTurns(light: boolean) {
  device.matches = light
  device.dispatchEvent(new Event('change'))
}

const { MODES, THEMES, currentAppearance, setAppearance } = await import('../src/lib/appearance.ts')

test('with nothing chosen it is Loopback in dark, also on a device set to light', () => {
  deviceTurns(true)
  assert.deepEqual(currentAppearance(), { theme: 'loopback', mode: 'dark', shown: 'dark' })
  deviceTurns(false)
})

test('a choice is on the page at once and kept in this browser', () => {
  setAppearance({ theme: 'sea' })
  setAppearance({ mode: 'light' })
  assert.deepEqual(currentAppearance(), { theme: 'sea', mode: 'light', shown: 'light' })
  assert.deepEqual(page.dataset, { theme: 'sea', mode: 'light' })
  assert.equal(page.bar.content, paletteOf('sea', 'light').value('bg'))
  assert.deepEqual([stored.get(THEME), stored.get(MODE)], ['sea', 'light'])
})

test('left to the system, it follows the device, and only then', () => {
  setAppearance({ theme: 'dusk', mode: 'system' })
  assert.equal(page.dataset.mode, 'dark')
  deviceTurns(true)
  assert.equal(page.dataset.mode, 'light')
  assert.deepEqual(currentAppearance(), { theme: 'dusk', mode: 'system', shown: 'light' })
  setAppearance({ mode: 'dark' })
  assert.equal(page.dataset.mode, 'dark')
  deviceTurns(false)
})

test('a choice made in another tab is followed here', () => {
  setAppearance({ theme: 'ink', mode: 'dark' })
  stored.set(THEME, 'volt')
  storageChanged(THEME)
  stored.set(MODE, 'light')
  storageChanged(MODE)
  assert.deepEqual(page.dataset, { theme: 'volt', mode: 'light' })
  stored.clear()
  storageChanged(null)
  assert.deepEqual(page.dataset, { theme: 'loopback', mode: 'dark' })
})

test('signing out, or in as someone else, leaves it alone', async () => {
  setAppearance({ theme: 'wildRose', mode: 'light' })
  const { authStorage } = await import('../src/lib/api.ts')
  assert.equal(authStorage.isSessionKey(THEME) || authStorage.isSessionKey(MODE), false)
  Object.assign(localStorage, { removeItem: (key: string) => void stored.delete(key) })
  authStorage.clear()
  storageChanged('loopback.token')
  assert.deepEqual(currentAppearance(), { theme: 'wildRose', mode: 'light', shown: 'light' })
  assert.deepEqual([stored.get(THEME), stored.get(MODE)], ['wildRose', 'light'])
})

test('a stored value the dashboard does not know reads as the default', () => {
  setAppearance({ theme: 'sea', mode: 'light' })
  stored.set(THEME, 'constructor')
  storageChanged(THEME)
  assert.deepEqual(currentAppearance(), { theme: 'loopback', mode: 'light', shown: 'light' })
  stored.set(MODE, 'sideways')
  storageChanged(MODE)
  assert.deepEqual(currentAppearance(), { theme: 'loopback', mode: 'dark', shown: 'dark' })
})

test('a choice still holds for the visit when the browser blocks storage', () => {
  setAppearance({ theme: 'loopback', mode: 'dark' })
  storageBlocked = true
  try {
    setAppearance({ theme: 'volt' })
    setAppearance({ mode: 'light' })
    assert.deepEqual(page.dataset, { theme: 'volt', mode: 'light' })
    assert.equal(stored.get(THEME), 'loopback')
  } finally {
    storageBlocked = false
  }
})

// ── before the page is drawn ──

const boot = new vm.Script(readFileSync(new URL('../src/boot/theme.js', import.meta.url), 'utf8'))

/** The page as the script leaves it, for what is stored now. */
function booted() {
  const target = newPage()
  boot.runInNewContext(browserWith(target))
  return { theme: target.dataset.theme, mode: target.dataset.mode, bar: target.bar.content }
}

test('the page starts in the colours it is going to have, whatever is stored', () => {
  for (const light of [false, true]) {
    deviceTurns(light)
    for (const theme of [...THEMES, 'later', 'constructor', undefined]) {
      for (const mode of [...MODES, 'sideways', undefined]) {
        stored.clear()
        if (theme) stored.set(THEME, theme)
        if (mode) stored.set(MODE, mode)
        storageChanged(null)
        assert.deepEqual(booted(), { ...page.dataset, bar: page.bar.content }, `${theme}, ${mode}, light: ${light}`)
      }
    }
  }
  deviceTurns(false)
})

test('the page starts in the default when storage is blocked', () => {
  stored.set(THEME, 'sea')
  storageBlocked = true
  try {
    assert.deepEqual(booted(), { theme: 'loopback', mode: 'dark', bar: paletteOf('loopback', 'dark').value('bg') })
  } finally {
    storageBlocked = false
  }
})

test('index.html has the default for a browser that runs no script', () => {
  const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8')
  assert.match(html, /<html [^>]*data-theme="loopback" data-mode="dark"/)
  assert.ok(html.includes(`name="theme-color" content="${paletteOf('loopback', 'dark').value('bg')}"`))
})
