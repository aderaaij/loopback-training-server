/*
 * lib/everyDay.ts: a day without a reading keeps its place on a chart.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { everyDay } from '../src/lib/everyDay'

process.env.TZ = 'America/New_York'

test('missing days get a blank row in their place', () => {
  const rows = [
    { date: '2026-12-01', weight: 63 },
    { date: '2026-12-02', weight: 63.2 },
    { date: '2026-12-05', weight: 62.9 },
  ]
  assert.deepEqual(everyDay(rows, 'date'), [
    rows[0],
    rows[1],
    { date: '2026-12-03', weight: null },
    { date: '2026-12-04', weight: null },
    rows[2],
  ])
})

test('the clocks changing neither adds a day nor loses one', () => {
  const across = (from: string, to: string) => everyDay([{ date: from }, { date: to }], 'date').map((d) => d.date.slice(8))
  assert.deepEqual(across('2026-03-07', '2026-03-10'), ['07', '08', '09', '10'])
  assert.deepEqual(across('2026-10-31', '2026-11-03'), ['31', '01', '02', '03'])
})

test('weeks are filled a week at a time', () => {
  const weeks = [{ week: '2026-11-30' }, { week: '2026-12-21' }]
  assert.deepEqual(
    everyDay(weeks, 'week', 7).map((w) => w.week),
    ['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21'],
  )
})

test('rows without a gap, and a date years off, are left as they are', () => {
  const whole = [{ date: '2026-12-01' }, { date: '2026-12-02' }]
  assert.equal(everyDay(whole, 'date'), whole)
  const stray = [{ date: '2026-12-01' }, { date: '9999-12-31' }]
  assert.equal(everyDay(stray, 'date'), stray)
  assert.deepEqual(everyDay([], 'date'), [])
})
