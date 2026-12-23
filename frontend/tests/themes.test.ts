/*
 * What every theme has to hold to, in dark and in light, measured on
 * styles/themes.css. The figures are the phone app's (PaletteTests.swift):
 * text that can be read on each surface, and colours with a meaning that can
 * be told apart. And that no colour is written down anywhere else.
 */
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { test } from 'node:test'
import { THEMES } from '../src/lib/appearance.ts'
import { tilesFor } from '../src/lib/mapTiles.ts'
import { type Rgba, blockOf, blocks, contrast, distance, over, paletteOf } from './themeColors.ts'

const MODES = ['dark', 'light'] as const
const cases = THEMES.flatMap((theme) => MODES.map((mode) => ({ theme, mode, ...paletteOf(theme, mode) })))
const SURFACES = ['bg', 'card', 'modal-bg', 'chip-bg', 'card-deep', 'hero-top', 'hero-bottom', 'bg-sidebar', 'input-bg']
const CARDS = ['card', 'card-deep']

const pairs = <T>(list: T[]): [T, T][] => list.flatMap((one, i) => list.slice(i + 1).map((other): [T, T] => [one, other]))
const atLeast = (value: number, least: number, what: string) =>
  assert.ok(value >= least, `${what}: ${value.toFixed(3)}, at least ${least}`)

test('every theme sets every variable, in dark and in light', () => {
  const all = [...blockOf('loopback', 'dark')!.keys()]
  for (const { theme, mode, names, value } of cases) {
    assert.deepEqual([...blockOf(theme, mode)!.keys()], all, `${theme}, ${mode}`)
    for (const name of names) assert.doesNotMatch(value(name), /var\(/)
  }
  assert.deepEqual([...blocks.get("[data-mode='light']")!.keys()], [...blocks.get("[data-mode='dark']")!.keys()])
  // Six themes, two modes, and what is worked out from them: no block for a theme nobody can choose.
  assert.equal(blocks.size, THEMES.length * MODES.length + 3)
})

for (const { theme, mode, color } of cases) {
  const dark = mode === 'dark'

  test(`${theme}, ${mode}: text stands out from every surface`, () => {
    const least: [string, number][] = [
      ['text', 10], ['text-2', 7], ['text-3', 4.8], ['muted', 4.5], ['faint', dark ? 2.3 : 3], ['disabled', 1.7],
      ['accent', 4.5], ['green', 4.5], ['blue', 4.5], ['amber', 4.5], ['purple-light', 4.5],
      // The red the app began with is a shade under on its lightest surface.
      ['red', dark ? 4 : 4.5],
      // The dashboard's own. Steel, and in Loopback purple, only colour icons.
      ['teal', 4.5], ['gold', 4.5], ['orange', 4.5], ['steel', dark ? 3 : 4.5], ['purple', 3],
    ]
    for (const surface of SURFACES) {
      for (const [name, ratio] of least) atLeast(contrast(color(name), color(surface)), ratio, `${name} on ${surface}`)
    }
  })

  test(`${theme}, ${mode}: text stands out from a tint of its own colour, and from the accent`, () => {
    for (const name of ['accent', 'green', 'blue', 'amber', 'red', 'purple']) {
      for (const surface of ['card', 'bg-sidebar', 'chip-bg']) {
        const tint = over(color(`color-mix(in srgb, var(--${name}) 16%, transparent)`), color(surface))
        // Dark is as it was before the themes, where red comes to 3.8.
        atLeast(contrast(color(`${name}-ink`), tint), dark && name === 'red' ? 3.7 : 4.5, `${name} on its tint on ${surface}`)
      }
    }
    // The kinds of a note have colours without an -ink of their own.
    for (const name of ['teal', 'gold']) {
      const tint = over(color(`color-mix(in srgb, var(--${name}) 16%, transparent)`), color('card'))
      atLeast(contrast(color(`color-mix(in srgb, var(--${name}) var(--tint-ink), var(--text))`), tint), 4.5, name)
    }
    atLeast(contrast(color('accent-text-on'), color('accent')), 4.5, 'text on the accent')
    // The week in the corner of the plan on Overview, at the middle of the glow: no fainter than it always was.
    const glow = over(color('color-mix(in srgb, var(--accent) var(--hero-glow), transparent)'), color('hero-top'))
    atLeast(contrast(color('muted'), glow), 2.8, 'the week on the glow')
  })

  test(`${theme}, ${mode}: colours with a meaning can be told apart`, () => {
    const meanings = ['green', 'blue', 'amber', 'red', 'purple-light']
    for (const name of meanings) atLeast(distance(color('accent'), color(name)), 0.09, `accent and ${name}`)
    for (const [one, other] of pairs(meanings)) {
      // Loopback's dark purple is the dashboard's own from before the themes, a shade nearer to blue than the app's.
      const least = theme === 'loopback' && dark && other === 'purple-light' ? 0.06 : 0.07
      atLeast(distance(color(one), color(other)), least, `${one} and ${other}`)
    }
  })

  test(`${theme}, ${mode}: the charts stand out from a card, and their series from each other`, () => {
    for (const zone of ['zone-1', 'zone-2', 'zone-3', 'zone-4', 'zone-5']) atLeast(contrast(color(zone), color('card')), 3, zone)
    for (const card of CARDS) {
      const marks = ['load-running', 'load-walking', 'load-cycling', 'load-strength',
        'macro-carbs', 'macro-protein', 'macro-fat', 'energy-in', 'energy-out', 'sleep-core', 'sleep-rem']
      for (const name of marks) atLeast(contrast(color(name), color(card)), 3, `${name} on ${card}`)
      atLeast(contrast(color('sleep-deep'), color(card)), 2, `sleep-deep on ${card}`)
    }
    // Sleep of which no stage is known is drawn in the grey of the small text.
    for (const stage of ['sleep-deep', 'sleep-core', 'sleep-rem']) {
      atLeast(distance(color('muted'), color(stage)), 0.07, `muted and ${stage}`)
    }
    atLeast(contrast(color('track'), color('card')), 1.12, 'an empty track')
    // Any two activities can end up next to each other in a week's bar; the
    // macros are always stacked in the same order.
    const load = ['running', 'walking', 'cycling', 'strength'].map((name) => `load-${name}`)
    const neighbours: [string, string][] = [
      ...pairs(load),
      ['macro-carbs', 'macro-protein'],
      ['macro-protein', 'macro-fat'],
      ['energy-in', 'energy-out'],
    ]
    for (const [one, other] of neighbours) {
      atLeast(distance(color(one), color(other)), 0.15, `${one} and ${other}`)
      for (const sight of ['protan', 'deutan'] as const) {
        atLeast(distance(color(one), color(other), sight), 0.08, `${one} and ${other}, ${sight}`)
      }
    }
  })

  test(`${theme}, ${mode}: the ring around what has the keyboard can be seen`, () => {
    const on = (surface: Rgba) => contrast(over(color('focus'), surface), surface)
    for (const surface of ['bg', 'card', 'modal-bg', 'bg-sidebar']) atLeast(on(color(surface)), dark ? 2.5 : 3, surface)
  })
}

test('no colour is written down outside themes.css', () => {
  const src = new URL('../src/', import.meta.url)
  // A QR code is black on white whatever the theme, and Strava's dot is Strava's.
  const allowed: Record<string, string[]> = {
    'styles/settings.css': ['#fff'],
    'components/InviteModal.tsx': ['#ffffff', '#000000'],
    'components/ConnectPhoneModal.tsx': ['#ffffff', '#000000'],
    'lib/activity.ts': ['#FC5200'],
  }
  // boot/theme.js has the page colours; appearance.test.ts compares them.
  const files = (readdirSync(src, { recursive: true }) as string[]).filter(
    (name) => /\.(css|tsx?)$/.test(name) && name !== 'styles/themes.css' && !name.startsWith('lib/locales/'),
  )
  assert.ok(files.length > 60)
  for (const name of files) {
    const text = readFileSync(new URL(name, src), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '')
    const found = text.match(/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b|\b(?:rgb|hsl)a?\(|(?<![-\w])(?:white|black)(?=[\s,;)'"]*[;,)'"])/gi) ?? []
    assert.deepEqual(found.filter((color) => !allowed[name]?.includes(color)), [], name)
  }
})

test('every variable a screen uses is there', () => {
  const src = new URL('../src/', import.meta.url)
  const known = new Set([...cases[0].names, 'font-body', 'font-display', 'font-mono', 'chip-color', 'det-cols', 'tilt'])
  for (const name of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.(css|tsx?)$/.test(name)) continue
    for (const [, used] of readFileSync(new URL(name, src), 'utf8').matchAll(/var\(--([\w-]+)[,)]/g)) {
      assert.ok(known.has(used), `--${used} in ${name}`)
    }
  }
})

test('the map is CARTO’s light one on a light page, and any other map stays as the server gave it', () => {
  const plain = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
  const keyed = 'https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}{r}.png?key=dark_all'
  assert.equal(tilesFor(plain, 'dark'), plain)
  assert.equal(tilesFor(plain, 'light'), 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png')
  assert.equal(tilesFor(keyed, 'light'), 'https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png?key=dark_all')
  const other = 'https://tiles.example.org/dark_all/{z}/{x}/{y}.png'
  assert.equal(tilesFor(other, 'light'), other)
})
