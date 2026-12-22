/*
 * lib/workoutTotals.ts: the month above the workouts list and the paces over a
 * run's splits.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { WorkoutSplit, WorkoutSummaryRow } from '../src/lib/types'
import { averageSplitPace, fastestSplitPace, monthRows, splitPace } from '../src/lib/workoutTotals'

const row = (period: string, count: number) => ({ period, count }) as WorkoutSummaryRow

test('this month is the month it is, not the newest one with a workout', () => {
  const rows = [row('2026-11-01 00:00:00+00:00', 19), row('2026-10-01 00:00:00+00:00', 12)]
  assert.deepEqual(monthRows(rows, '2026-11-30'), [rows[0]])
  assert.deepEqual(monthRows(rows, '2026-12-01'), [])
})

test('the average pace counts each split by its distance', () => {
  // Two kilometres at 6:00 and 100 m at 4:00.
  const splits: WorkoutSplit[] = [
    { distance: 1000, duration: 360 },
    { distance: 1000, duration: 360 },
    { distance: 100, duration: 24 },
  ]
  assert.equal(Math.round(averageSplitPace(splits)!), Math.round(744 / 2.1))
  assert.equal(averageSplitPace([]), null)
})

test('a short last piece is not the fastest kilometre', () => {
  const splits: WorkoutSplit[] = [{ pace: 370, distance: 1000 }, { pace: 360, distance: 1003 }, { pace: 240, distance: 90 }]
  assert.equal(fastestSplitPace(splits), 360)
  // A run of less than one split has nothing else.
  assert.equal(fastestSplitPace(splits.slice(2)), 240)
})

test('a split without the figures for it has no pace', () => {
  assert.equal(splitPace({ duration: 300 }), null)
  assert.equal(splitPace({ duration: 0, distance: 0 }), null)
  assert.equal(splitPace({ duration: 180, distance: 500 }), 360)
})
