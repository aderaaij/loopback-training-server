/*
 * lib/sleepTiming.ts: clock times around midnight on the bed-to-wake chart.
 * New York, because the times come in the athlete's zone and must not turn
 * into this browser's.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { clockNear, clockText, hourScale, minutesFrom, nightBar } from '../src/lib/sleepTiming.ts'
import type { SleepNight } from '../src/lib/types.ts'

process.env.TZ = 'America/New_York'

const night = (date: string, fell_asleep: string, woke_up: string): SleepNight => ({
  date,
  fell_asleep,
  woke_up,
  time_zone: 'Europe/Lisbon',
  asleep_seconds: 25200,
  awake_seconds: 600,
  unrecorded_seconds: 0,
  awakenings: 2,
  other_sleep_seconds: 0,
  counted: true,
})

test('a time is read as the clock showed it, before or after midnight', () => {
  assert.equal(minutesFrom('2026-12-10', '2026-12-09T23:10:00Z'), -50)
  assert.equal(minutesFrom('2026-12-10', '2026-12-10T00:20:00+09:00'), 20)
  assert.equal(minutesFrom('2026-12-10', '2026-12-10T07:00:30+01:00'), 420)
  // The first of a month, and the night the clocks went forward in Lisbon.
  assert.equal(minutesFrom('2026-12-01', '2026-11-30T22:00:00Z'), -120)
  assert.equal(minutesFrom('2026-03-29', '2026-03-28T23:30:00Z'), -30)
  assert.equal(minutesFrom('2026-03-29', '2026-03-29T07:00:00+01:00'), 420)
})

test('and goes back to a clock time', () => {
  assert.equal(clockText(-50), '23:10')
  assert.equal(clockText(0), '00:00')
  assert.equal(clockText(-0.4), '00:00')
  assert.equal(clockText(420), '07:00')
})

test('a usual time lands on the side of midnight the nights are on', () => {
  assert.equal(clockNear('23:50', 10), -10)
  assert.equal(clockNear('00:10', -30), 10)
  assert.equal(clockNear('07:00', 400), 420)
  assert.equal(clockNear('13:00', 700), 780)
})

test('a week of nights averages across midnight', () => {
  const bar = nightBar('2026-12-07', [
    night('2026-12-09', '2026-12-08T23:40:00Z', '2026-12-09T07:00:00Z'),
    night('2026-12-10', '2026-12-10T00:20:00Z', '2026-12-10T08:00:00Z'),
  ])
  assert.deepEqual([clockText(bar.start), clockText(bar.end), bar.nights], ['00:00', '07:30', 2])
})

test('the scale runs over whole hours and names a few', () => {
  const bar = nightBar('2026-12-10', [night('2026-12-10', '2026-12-09T22:40:00Z', '2026-12-10T07:20:00Z')])
  const { from, to, ticks } = hourScale([bar])
  assert.deepEqual([clockText(from), clockText(to)], ['22:00', '08:00'])
  assert.deepEqual(ticks.map(clockText), ['22:00', '00:00', '02:00', '04:00', '06:00', '08:00'])
})
