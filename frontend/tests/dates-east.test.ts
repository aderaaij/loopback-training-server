/*
 * The dates in lib/format.ts east of Greenwich, where a day read as midnight
 * UTC is the right day with a time nobody set. Cairo, because it also has the
 * hardest day there is: when its clocks go forward they go from midnight to
 * one, so that day has no midnight. dates.test.ts has the west.
 */
import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import { addDays, fmtDay, fmtDayYear, fmtDowDayTime, startOfWeek, toDateKey, todayKey } from '../src/lib/format.ts'
import { setLanguageChoice } from '../src/lib/language.ts'

// One zone for the whole file, see dates.test.ts.
process.env.TZ = 'Africa/Cairo'

beforeEach(() => setLanguageChoice('en'))
afterEach(() => mock.timers.reset())

test('these tests run on Cairo time, where one day a year has no midnight', () => {
  assert.equal(new Date(2026, 0, 15).getTimezoneOffset(), -120)
  assert.equal(new Date(2026, 6, 15).getTimezoneOffset(), -180)
  // Friday 24 April 2026 began at one o'clock.
  assert.equal(new Date(2026, 3, 24).getHours(), 1)
})

test('a day without a time shows as that day, with no time', () => {
  assert.equal(fmtDay('2026-06-30'), '30 JUN')
  assert.equal(fmtDayYear('2027-01-01'), '1 JAN 2027')
  assert.equal(fmtDowDayTime('2026-07-02'), 'THU 2 JUL')
  assert.equal(fmtDowDayTime('2026-12-09'), 'WED 9 DEC')
})

test('the day without a midnight still shows as that day, with no time', () => {
  assert.equal(fmtDay('2026-04-24'), '24 APR')
  assert.equal(fmtDowDayTime('2026-04-24'), 'FRI 24 APR')
})

test('a moment shows as the day and time it is here', () => {
  // Half past one at night on 1 July in Cairo, still 30 June in UTC.
  assert.equal(fmtDay('2026-06-30T22:30:00Z'), '1 JUL')
  assert.equal(fmtDowDayTime('2026-06-30T22:30:00Z'), 'WED 1 JUL · 01:30')
  assert.equal(toDateKey(new Date('2026-06-30T22:30:00Z')), '2026-07-01')
})

test('today is the day here, not the day in UTC', () => {
  // Half past midnight on New Year's Day. UTC is in the old year.
  mock.timers.enable({ apis: ['Date'], now: new Date('2026-12-31T22:30:00Z') })
  assert.equal(todayKey(), '2027-01-01')
})

test('stepping a day at a time passes the day without a midnight once', () => {
  assert.equal(toDateKey(addDays(new Date(2026, 3, 23), 1)), '2026-04-24')
  assert.equal(toDateKey(addDays(new Date(2026, 3, 23), 2)), '2026-04-25')
  const keys: string[] = []
  for (let d = new Date(2026, 0, 1); d.getFullYear() === 2026; d = addDays(d, 1)) keys.push(toDateKey(d))
  assert.equal(keys.length, 365)
  assert.equal(new Set(keys).size, 365)
  assert.equal(keys[113], '2026-04-24')
})

test('the week of the day without a midnight starts on the right day', () => {
  assert.equal(toDateKey(startOfWeek(new Date(2026, 3, 24, 12, 0), 'monday')), '2026-04-20')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 3, 24, 12, 0), 'sunday')), '2026-04-19')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 3, 24), 'monday')), '2026-04-20')
  // The Sunday after it closes that week, or opens the next.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 3, 26), 'monday')), '2026-04-20')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 3, 26), 'sunday')), '2026-04-26')
})
