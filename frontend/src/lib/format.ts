import { currentLocale, t } from './language'
import type { Units } from './units'
import type { WeekStart } from './weekStart'

/**
 * Formatting helpers. Backend units: duration seconds, distance meters, pace
 * seconds-per-km, weight kg, energy kcal. The API stays metric; the helpers
 * below that take `units` convert for display only.
 *
 * Numbers and the names of months and weekdays follow the dashboard's language
 * (lib/language.ts) through `Intl`. The layout of a date stays ours: `Intl`
 * only supplies the names, so "30 JUN" does not become "30/06".
 */

const M_PER_MI = 1609.344
const LB_PER_KG = 2.2046226218

// Building an Intl formatter is slow next to using one, and charts format hundreds of labels.
const numberFormats = new Map<string, Intl.NumberFormat>()
const nameFormats = new Map<string, Intl.DateTimeFormat>()

/**
 * A number in the dashboard's language: "5.25" or "5,25". No thousands
 * separator unless asked for, as `toFixed` had none.
 */
export function fmtNumber(value: number, digits = 0, grouping = false): string {
  const key = `${currentLocale()}:${digits}:${grouping}`
  let format = numberFormats.get(key)
  if (!format) {
    format = new Intl.NumberFormat(currentLocale(), {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
      useGrouping: grouping,
    })
    numberFormats.set(key, format)
  }
  return format.format(value)
}

/**
 * A number with the decimals it was written with, up to `maxDigits`, in the
 * dashboard's language: "4.75", "4,75", "32". For a value whose precision
 * somebody else chose (a goal the coach wrote), which `fmtNumber` would pad
 * or round to a fixed width.
 */
export function fmtNumberUpTo(value: number, maxDigits = 3): string {
  const key = `${currentLocale()}:upTo${maxDigits}`
  let format = numberFormats.get(key)
  if (!format) {
    format = new Intl.NumberFormat(currentLocale(), { maximumFractionDigits: maxDigits, useGrouping: false })
    numberFormats.set(key, format)
  }
  return format.format(value)
}

/** An `Intl` date formatter for the dashboard's language, kept per language and shape. */
function dateFormat(part: 'month' | 'weekday', width: 'short' | 'narrow' | 'long', year = false): Intl.DateTimeFormat {
  const locale = currentLocale()
  const key = `${locale}:${part}:${width}:${year}`
  let format = nameFormats.get(key)
  if (!format) {
    format = new Intl.DateTimeFormat(locale, { [part]: width, ...(year ? { year: 'numeric' } : {}) })
    nameFormats.set(key, format)
  }
  return format
}

/**
 * Three-letter upper-case name from `Intl`: "JUN", "THU", and in Portuguese
 * "JUN", "QUI". Cut to three because some languages have no short form of
 * their own ("quinta").
 */
function shortName(d: Date, part: 'month' | 'weekday'): string {
  return dateFormat(part, 'short').format(d).replace('.', '').slice(0, 3).toLocaleUpperCase(currentLocale())
}

/** A day the API sent without a time: plan dates, calendar entries, health days. */
const DAY_ONLY = /^\d{4}-\d{2}-\d{2}$/

/**
 * `new Date` reads "2026-06-30" as midnight UTC, which is the evening of the
 * 29th west of Greenwich and the 30th at one or two at night east of it. A
 * day without a time is that day wherever the dashboard is open, so it is
 * read as local midnight. Anything with a time is a moment, and `Date`'s.
 */
function parseDate(iso: string): Date {
  return new Date(DAY_ONLY.test(iso) ? `${iso}T00:00:00` : iso)
}

export function fmtDuration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  const s = Math.round(seconds)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
  return `${m}:${String(sec).padStart(2, '0')}`
}

export function fmtDurationLong(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  const m = Math.round(seconds / 60)
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  const rm = m % 60
  return rm === 0 ? `${h} h` : `${h}h ${String(rm).padStart(2, '0')}m`
}

/** Sleep style: 7:24 (hours:minutes) from seconds. */
export function fmtHoursMinutes(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  const m = Math.round(seconds / 60)
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`
}

export const distanceUnit = (units: Units) => (units === 'imperial' ? 'mi' : 'km')
export const paceUnit = (units: Units) => (units === 'imperial' ? '/mi' : '/km')
export const weightUnit = (units: Units) => (units === 'imperial' ? 'lb' : 'kg')

/** Meters → km or mi, as a number (no unit, no rounding). */
export function distanceValue(meters: number, units: Units): number {
  return units === 'imperial' ? meters / M_PER_MI : meters / 1000
}

/** Kilometers (plan targets, weekly totals) → km or mi, rounded to one decimal. */
export function kmDisplay(km: number, units: Units): number {
  return Number(distanceValue(km * 1000, units).toFixed(1))
}

/** The same, as text in the dashboard's language: "20" or "20,5". */
export function fmtKm(km: number, units: Units): string {
  const value = kmDisplay(km, units)
  return fmtNumber(value, Number.isInteger(value) ? 0 : 1)
}

/** Short distance label for tight spots: "mi" or "k" (after the number). */
export const distanceShortUnit = (units: Units) => (units === 'imperial' ? ' mi' : 'k')

export function fmtDistance(meters: number | null | undefined, units: Units, digits = 2): string {
  if (meters == null || !Number.isFinite(meters)) return '—'
  return `${fmtNumber(distanceValue(meters, units), digits)} ${distanceUnit(units)}`
}

/** km or mi → meters; null for anything else (meters included, which callers keep as is). */
export function toMeters(value: number, unit: string | undefined): number | null {
  switch (unit?.trim().toLowerCase()) {
    case 'kilometers':
    case 'kilometres':
    case 'km':
      return value * 1000
    case 'miles':
    case 'mile':
    case 'mi':
      return value * M_PER_MI
    default:
      return null
  }
}

/** A distance goal's value in meters; goals are authored in meters, km or miles. */
export function goalMeters(value: number, unit: string | undefined): number {
  return toMeters(value, unit) ?? value
}

/**
 * Converts a free-form `{target, unit}` from a plan goal when the unit is a
 * known distance unit; anything else comes back unchanged.
 */
export function convertGoalTarget(
  target: number,
  unit: string,
  units: Units,
): { target: number; unit: string } {
  const meters = toMeters(target, unit)
  if (meters == null) return { target, unit }
  return { target: Number(distanceValue(meters, units).toFixed(1)), unit: distanceUnit(units) }
}

/** Kilograms → kg or lb, as a number. */
export function weightValue(kg: number, units: Units): number {
  return units === 'imperial' ? kg * LB_PER_KG : kg
}

export function fmtWeight(kg: number | null | undefined, units: Units, digits = 1): string {
  if (kg == null || !Number.isFinite(kg)) return '—'
  return `${fmtNumber(weightValue(kg, units), digits)} ${weightUnit(units)}`
}

/** A temperature sent in °C, as "36.2 °C" or "97.2 °F". */
export function fmtTemperature(celsius: number | null | undefined, units: Units, digits = 1): string {
  if (celsius == null || !Number.isFinite(celsius)) return '—'
  return `${fmtNumber(temperatureValue(celsius, units), digits)} ${temperatureUnit(units)}`
}

export const temperatureUnit = (units: Units) => (units === 'imperial' ? '°F' : '°C')

/** °C → °C or °F, as a number. */
export function temperatureValue(celsius: number, units: Units): number {
  return units === 'imperial' ? celsius * 1.8 + 32 : celsius
}

/** Pace from seconds-per-km → "6:29" per km, or per mile when imperial. */
export function fmtPace(secPerKm: number | null | undefined, units: Units): string {
  if (secPerKm == null || !Number.isFinite(secPerKm) || secPerKm <= 0) return '—'
  const perUnit = units === 'imperial' ? secPerKm * (M_PER_MI / 1000) : secPerKm
  const m = Math.floor(perUnit / 60)
  const s = Math.round(perUnit % 60)
  return s === 60 ? `${m + 1}:00` : `${m}:${String(s).padStart(2, '0')}`
}

/** Pace with its unit: "6:29 /km" or "10:26 /mi". */
export function fmtPaceWithUnit(secPerKm: number | null | undefined, units: Units): string {
  return `${fmtPace(secPerKm, units)} ${paceUnit(units)}`
}

/** Seconds per km — always metric, convert with `fmtPace`. */
export function paceOf(durationSec: number | null | undefined, meters: number | null | undefined): number | null {
  if (!durationSec || !meters || meters < 100) return null
  return durationSec / (meters / 1000)
}

export function fmtKcal(kcal: number | null | undefined): string {
  if (kcal == null || !Number.isFinite(kcal)) return '—'
  return `${fmtNumber(Math.round(kcal), 0, true)} kcal`
}

/** "30 JUN" style. */
export function fmtDay(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = parseDate(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return `${d.getDate()} ${shortName(d, 'month')}`
}

/** "30 JUN 2026" style. */
export function fmtDayYear(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = parseDate(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return `${d.getDate()} ${shortName(d, 'month')} ${d.getFullYear()}`
}

/** "30 JUN", and "30 JUN 2019" when that was another year: for a list that goes back further than one. */
export function fmtDayPast(iso: string | null | undefined): string {
  if (!iso) return '—'
  return parseDate(iso).getFullYear() === new Date().getFullYear() ? fmtDay(iso) : fmtDayYear(iso)
}

/** "THU 2 JUL · 07:00" style. */
export function fmtDowDayTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = parseDate(iso)
  if (Number.isNaN(d.getTime())) return '—'
  const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  // A day without a time has none to show, also where the clocks skip midnight that day.
  const time = DAY_ONLY.test(iso) || (d.getHours() === 0 && d.getMinutes() === 0) ? '' : ` · ${hm}`
  return `${shortName(d, 'weekday')} ${d.getDate()} ${shortName(d, 'month')}${time}`
}

/** "THU 2 JUL 2026" style, for a moment that is already a `Date`. */
export function fmtDowDayYear(d: Date): string {
  return `${shortName(d, 'weekday')} ${d.getDate()} ${shortName(d, 'month')} ${d.getFullYear()}`
}

/**
 * A month as a heading: "July 2026", and in Portuguese "Julho de 2026". The
 * order and the words between are the language's; the first letter is upper
 * case because it stands alone.
 */
export function fmtMonthYear(d: Date): string {
  const text = dateFormat('month', 'long', true).format(d)
  return text.charAt(0).toLocaleUpperCase(currentLocale()) + text.slice(1)
}

/** A weekday on the calendar: one letter ("T") or three ("THU"). */
export function weekdayName(d: Date, width: 'narrow' | 'short'): string {
  return width === 'short' ? shortName(d, 'weekday') : dateFormat('weekday', 'narrow').format(d)
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = parseDate(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function relTime(iso: string | null | undefined): string {
  if (!iso) return t('never')
  const d = parseDate(iso)
  if (Number.isNaN(d.getTime())) return t('never')
  const mins = Math.floor((Date.now() - d.getTime()) / 60000)
  if (mins < 1) return t('now')
  if (mins < 60) return t('{n}m ago', { n: mins })
  const hours = Math.floor(mins / 60)
  if (hours < 24) return t('{n}h ago', { n: hours })
  const days = Math.floor(hours / 24)
  if (days < 30) return t('{n}d ago', { n: days })
  return fmtDay(iso)
}

/** Compact label for a token's last-seen client User-Agent, null when unknown. */
export function clientLabel(ua: string | null | undefined): string | null {
  if (!ua) return null
  const app = ua.match(/^Loopback-iOS\/(\S+)/i)
  if (app) return `Loopback iOS ${app[1]}`
  if (ua.startsWith('Mozilla/')) return 'browser'
  // "python-httpx/0.28.1 (…)" → "python-httpx": product name without version noise.
  return ua.split(' ')[0].split('/')[0].slice(0, 24)
}

export function fmtBytes(n: number | null | undefined): string {
  if (n == null) return '—'
  if (n < 1024) return `${n} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let v = n
  let i = -1
  do {
    v /= 1024
    i++
  } while (v >= 1024 && i < units.length - 1)
  return `${v >= 100 ? Math.round(v) : fmtNumber(v, 1)} ${units[i]}`
}

/** Local YYYY-MM-DD (calendar math must not go through UTC). */
export function toDateKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** The day a moment falls on here, as YYYY-MM-DD: what a date input wants. */
export function dayKeyOf(iso: string): string {
  return toDateKey(parseDate(iso))
}

export function todayKey(): string {
  return toDateKey(new Date())
}

export function addDays(d: Date, days: number): Date {
  const out = new Date(d)
  out.setDate(out.getDate() + days)
  return out
}

/** First day (Monday by default, or Sunday) of the week containing d. */
export function startOfWeek(d: Date, weekStart: WeekStart = 'monday'): Date {
  const out = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  const offset = weekStart === 'sunday' ? out.getDay() : (out.getDay() + 6) % 7
  out.setDate(out.getDate() - offset)
  return out
}
