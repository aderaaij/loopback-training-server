/*
 * lib/sleepBars.ts: a night of which no stage was recorded is sleep, and says
 * nothing about deep, core or REM.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { sleepBar } from '../src/lib/sleepBars.ts'
import type { HealthMetricsDay, SleepStages } from '../src/lib/types.ts'

const HOUR = 3600
const night = (hours: number | null, sleep_stages: SleepStages | null) =>
  ({ date: '2026-07-02', sleep_duration: hours == null ? null : hours * HOUR, sleep_stages }) as HealthMetricsDay

const staged = night(8, { deep: 1 * HOUR, core: 5 * HOUR, rem: 2 * HOUR, awake: 600 })
const bar = (...rows: HealthMetricsDay[]) => sleepBar(rows, 'k', 'l')

test('a night with stages is drawn as them', () => {
  const b = bar(staged)
  assert.deepEqual([b.deep, b.core, b.rem, b.unspecified], [HOUR, 5 * HOUR, 2 * HOUR, 0])
  assert.equal(b.stagedNights, 1)
})

test('a night without stages is all unknown, however the server says it', () => {
  for (const stages of [{ unspecified: 8 * HOUR }, { unspecified: 8 * HOUR, awake: 600 }, {}, null]) {
    const b = bar(night(8, stages))
    assert.deepEqual([b.deep, b.core, b.rem, b.unspecified], [0, 0, 0, 8 * HOUR])
    assert.deepEqual([b.nights, b.stagedNights, b.duration], [1, 0, 8 * HOUR])
  }
})

test('a night with stages for a part of it adds up to the whole', () => {
  const b = bar(night(6, { core: 3 * HOUR, rem: 1 * HOUR, unspecified: 2 * HOUR }))
  assert.equal(b.deep + b.core + b.rem + b.unspecified, b.duration)
  assert.equal(b.stagedNights, 1)
})

test('a week averages the stages over the nights that have them, and the sleep over all', () => {
  const b = bar(staged, night(4, { unspecified: 4 * HOUR }), night(null, null))
  assert.deepEqual([b.deep, b.core, b.rem, b.unspecified], [HOUR, 5 * HOUR, 2 * HOUR, 0])
  assert.deepEqual([b.nights, b.stagedNights, b.duration], [2, 1, 6 * HOUR])
})

test('a day without sleep has no bar', () => {
  const b = bar(night(null, null))
  assert.deepEqual([b.nights, b.duration, b.unspecified], [0, null, 0])
})
