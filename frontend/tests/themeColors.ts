/*
 * Reads styles/themes.css the way a browser does, as far as that file goes:
 * which block applies to a theme in a mode, var(), calc() and color-mix().
 * And measures colours: WCAG contrast, and distance in OKLab, where equal
 * steps look about equally far apart.
 */
import { readFileSync } from 'node:fs'

export type Rgba = [r: number, g: number, b: number, alpha: number]

const css = readFileSync(new URL('../src/styles/themes.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** Selector to its variables, in the order of the file. */
export const blocks = new Map(
  [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, selector, body]) => [
    selector.trim(),
    new Map([...body.matchAll(/--([\w-]+):\s*([^;]+);/g)].map(([, name, value]) => [name, value.trim()])),
  ]),
)

export const blockOf = (theme: string, mode: string) => blocks.get(`[data-theme='${theme}'][data-mode='${mode}']`)

/** Splits at the commas that are not inside brackets. */
function parts(text: string): string[] {
  const out = ['']
  let depth = 0
  for (const char of text) {
    if (char === '(') depth++
    if (char === ')') depth--
    if (char === ',' && depth === 0) out.push('')
    else out[out.length - 1] += char
  }
  return out.map((part) => part.trim())
}

function mix(one: Rgba, share: number, other: Rgba): Rgba {
  const alpha = one[3] * share + other[3] * (1 - share)
  if (alpha === 0) return [0, 0, 0, 0]
  const channel = (i: 0 | 1 | 2) => (one[i] * one[3] * share + other[i] * other[3] * (1 - share)) / alpha
  return [channel(0), channel(1), channel(2), alpha]
}

/** The colours of one theme in one mode; `color('text-3')` or any CSS colour in those variables. */
export function paletteOf(theme: string, mode: string) {
  const own = blockOf(theme, mode)
  if (!own) throw new Error(`no block for ${theme}, ${mode}`)
  const variables = new Map([...blocks.get('[data-theme]')!, ...blocks.get(`[data-mode='${mode}']`)!, ...own])

  function expand(text: string): string {
    return text.replace(/var\(--([\w-]+)\)/g, (_, name: string) => {
      const value = variables.get(name)
      if (value === undefined) throw new Error(`--${name} is not set in ${theme}, ${mode}`)
      return expand(value)
    })
  }

  function parse(text: string): Rgba {
    if (text === 'transparent') return [0, 0, 0, 0]
    if (/^#[0-9a-f]{6}$/.test(text)) {
      const channel = (at: number) => parseInt(text.slice(at, at + 2), 16) / 255
      return [channel(1), channel(3), channel(5), 1]
    }
    const rgb = /^rgb\((\d+) (\d+) (\d+)(?: \/ ([\d.]+))?\)$/.exec(text)
    if (rgb) return [+rgb[1] / 255, +rgb[2] / 255, +rgb[3] / 255, +(rgb[4] ?? 1)]
    const mixed = /^color-mix\(in srgb,(.*)\)$/s.exec(text)
    if (!mixed) throw new Error(`cannot read the colour ${text}`)
    const [first, second] = parts(mixed[1])
    const share = /^(.*?)\s+(?:calc\(([\d.]+)% \* ([\d.]+)\)|([\d.]+)%)$/s.exec(first)
    if (!share) throw new Error(`no share in ${text}`)
    return mix(parse(share[1]), share[4] ? +share[4] / 100 : (+share[2] * +share[3]) / 100, parse(second))
  }

  return {
    names: [...variables.keys()],
    value: (name: string) => expand(`var(--${name})`),
    color: (nameOrCss: string) => parse(expand(nameOrCss.includes('(') ? nameOrCss : `var(--${nameOrCss})`)),
  }
}

/** What a see-through colour looks like on a solid one. */
export const over = (color: Rgba, under: Rgba): Rgba => mix([color[0], color[1], color[2], 1], color[3], under)

const linear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
const linearRgb = ([r, g, b]: Rgba): number[] => [linear(r), linear(g), linear(b)]

export function contrast(one: Rgba, other: Rgba): number {
  const [low, high] = [one, other]
    .map(linearRgb)
    .map(([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b)
    .sort((a, b) => a - b)
  return (high + 0.05) / (low + 0.05)
}

/** Red-green colour blindness, complete: Machado, Oliveira and Fernandes (2009). */
const BLINDNESS = {
  protan: [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998],
  deutan: [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.01182, 0.04294, 0.968881],
}

function lab(color: Rgba, sight?: keyof typeof BLINDNESS): number[] {
  let [r, g, b] = linearRgb(color)
  if (sight) {
    const m = BLINDNESS[sight]
    const seen = [0, 3, 6].map((row) => Math.min(1, Math.max(0, m[row] * r + m[row + 1] * g + m[row + 2] * b)))
    ;[r, g, b] = seen
  }
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ]
}

export function distance(one: Rgba, other: Rgba, sight?: keyof typeof BLINDNESS): number {
  const [a, b] = [lab(one, sight), lab(other, sight)]
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])
}
