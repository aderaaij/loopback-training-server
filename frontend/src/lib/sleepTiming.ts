/**
 * Clock times on the bed-to-wake chart.
 *
 * A night is drawn on the scale of its own day: minutes since the midnight
 * before the morning it ended on, so 23:10 the evening before is -50 and
 * 07:00 is 420. The times are read off the text the API sends and never
 * through `Date`, which would turn them into this browser's zone; they are
 * already in the athlete's.
 */
import type { SleepNight } from './types'

const DAY = 24 * 60

/** Minutes from the start of `day` to the wall-clock time in an ISO moment. */
export function minutesFrom(day: string, moment: string): number {
  const days = (Date.parse(moment.slice(0, 10)) - Date.parse(day)) / 86_400_000
  return days * DAY + Number(moment.slice(11, 13)) * 60 + Number(moment.slice(14, 16))
}

/** A clock time ("23:12") on that same scale, on the side of midnight that is
 *  nearest to `near`, a time already on it. */
export function clockNear(clock: string, near: number): number {
  const [h, m] = clock.split(':').map(Number)
  const minutes = h * 60 + m
  return minutes + Math.round((near - minutes) / DAY) * DAY
}

/** Back to a clock time: -50 is "23:10". */
export function clockText(minutes: number): string {
  const m = ((Math.round(minutes) % DAY) + DAY) % DAY
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}

/** One drawn bar: a night, or a week of nights averaged. */
export interface NightBar {
  key: string
  nights: number
  start: number
  end: number
  asleep: number
  awake: number
  awakenings: number
}

const mean = (values: number[]) => values.reduce((a, b) => a + b, 0) / values.length

/** The average of some nights, each measured from its own day. */
export function nightBar(key: string, nights: SleepNight[]): NightBar {
  return {
    key,
    nights: nights.length,
    start: mean(nights.map((n) => minutesFrom(n.date, n.fell_asleep))),
    end: mean(nights.map((n) => minutesFrom(n.date, n.woke_up))),
    asleep: mean(nights.map((n) => n.asleep_seconds)),
    awake: mean(nights.map((n) => n.awake_seconds)),
    awakenings: mean(nights.map((n) => n.awakenings)),
  }
}

/** The hours the chart runs over, and the ones it names: whole hours around
 *  every bar, with at most about six labels. */
export function hourScale(bars: NightBar[]): { from: number; to: number; ticks: number[] } {
  const from = Math.floor(Math.min(...bars.map((b) => b.start)) / 60) * 60
  const to = Math.ceil(Math.max(...bars.map((b) => b.end)) / 60) * 60
  const step = [2, 3, 4, 6].find((h) => (to - from) / 60 / h <= 6) ?? 12
  const ticks: number[] = []
  for (let m = Math.ceil(from / (step * 60)) * step * 60; m <= to; m += step * 60) ticks.push(m)
  return { from, to, ticks }
}
