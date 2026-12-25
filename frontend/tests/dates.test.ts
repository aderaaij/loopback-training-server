/*
 * The dates in lib/format.ts, and the week arithmetic the calendar is built
 * on, in a time zone west of Greenwich that has daylight saving. That is
 * where a calendar day drifts if it is taken through UTC on the way.
 * dates-east.test.ts has the other side of the world.
 */
import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import {
  addDays,
  dayKeyOf,
  fmtDay,
  fmtDayYear,
  fmtDowDayTime,
  fmtDowDayYear,
  fmtMonthYear,
  fmtTime,
  relTime,
  startOfWeek,
  toDateKey,
  todayKey,
  weekdayName,
} from '../src/lib/format.ts'
import { setLanguageChoice } from '../src/lib/language.ts'
import { nl } from '../src/lib/locales/nl.ts'
import { ptPT } from '../src/lib/locales/pt-PT.ts'

// One zone for the whole file: format.ts keeps its Intl formatters, and a
// formatter keeps the zone it was made in. In 2026 New York's clocks went
// forward on Sunday 8 March and back on Sunday 1 November.
process.env.TZ = 'America/New_York'

const SUNDAY = 0
const MONDAY = 1

beforeEach(() => setLanguageChoice('en'))
afterEach(() => mock.timers.reset())

/** The clock on the wall says `iso`. */
function setNow(iso: string) {
  mock.timers.enable({ apis: ['Date'], now: new Date(iso) })
}

test('these tests run on New York time', () => {
  assert.equal(new Date(2026, 0, 15).getTimezoneOffset(), 300)
  assert.equal(new Date(2026, 6, 15).getTimezoneOffset(), 240)
})

// ── a day the API sent without a time ──

test('a day without a time shows as that day', () => {
  assert.equal(fmtDay('2026-06-30'), '30 JUN')
  assert.equal(fmtDay('2026-01-01'), '1 JAN')
  assert.equal(fmtDay('2026-03-08'), '8 MAR')
  assert.equal(fmtDayYear('2026-12-31'), '31 DEC 2026')
  // Not the last day of the year before.
  assert.equal(fmtDayYear('2027-01-01'), '1 JAN 2027')
})

test('a day without a time shows its weekday and no time', () => {
  assert.equal(fmtDowDayTime('2026-07-02'), 'THU 2 JUL')
  assert.equal(fmtDowDayTime('2026-12-07'), 'MON 7 DEC')
  assert.equal(fmtDowDayTime('2027-01-01'), 'FRI 1 JAN')
})

// ── a moment ──

test('a moment shows as the day it is here', () => {
  // Half past ten in the evening of 30 June in New York, already 1 July in UTC.
  assert.equal(fmtDay('2026-07-01T02:30:00Z'), '30 JUN')
  assert.equal(fmtDayYear('2027-01-01T03:00:00Z'), '31 DEC 2026')
  assert.equal(fmtDay('2026-07-01T12:00:00+02:00'), '1 JUL')
})

test('the end of a day here is that day in a date input', () => {
  // What the note editor saves for 31 December, already January in UTC.
  assert.equal(dayKeyOf(new Date('2026-12-31T23:59:59').toISOString()), '2026-12-31')
  assert.equal(dayKeyOf('2026-12-31'), '2026-12-31')
})

test('a moment shows weekday, day and time, the time in 24 hours', () => {
  assert.equal(fmtDowDayTime('2026-07-02T11:00:00Z'), 'THU 2 JUL · 07:00')
  assert.equal(fmtDowDayTime('2026-07-02T22:05:00Z'), 'THU 2 JUL · 18:05')
  // Winter time: five hours behind UTC, not four.
  assert.equal(fmtDowDayTime('2026-12-09T11:00:00Z'), 'WED 9 DEC · 06:00')
})

test('a moment at midnight shows no time', () => {
  assert.equal(fmtDowDayTime('2026-07-02T04:00:00Z'), 'THU 2 JUL')
})

test('a time of day is padded to two digits', () => {
  assert.equal(fmtTime('2026-07-02T11:05:00Z'), '07:05')
  assert.equal(fmtTime('2026-12-09T23:30:00Z'), '18:30')
  assert.equal(fmtTime('2026-07-02T04:00:00Z'), '00:00')
})

test('a date that is missing or cannot be read shows a dash', () => {
  for (const fmt of [fmtDay, fmtDayYear, fmtDowDayTime, fmtTime]) {
    assert.equal(fmt(null), '—')
    assert.equal(fmt(undefined), '—')
    assert.equal(fmt(''), '—')
    assert.equal(fmt('next week'), '—')
    assert.equal(fmt('2026-13-45'), '—')
  }
})

test('months and weekdays take their names from the language', () => {
  setLanguageChoice('nl')
  assert.equal(fmtDay('2026-03-05'), '5 MRT')
  assert.equal(fmtDowDayTime('2026-12-09'), 'WO 9 DEC')
  setLanguageChoice('pt-PT')
  assert.equal(fmtDay('2026-12-07'), '7 DEZ')
  assert.equal(fmtDowDayTime('2026-07-02T11:00:00Z'), 'QUI 2 JUL · 07:00')
  assert.equal(fmtDayYear('2026-02-01'), '1 FEV 2026')
})

test('a date that is already a moment shows weekday, day, month and year', () => {
  assert.equal(fmtDowDayYear(new Date(2026, 6, 2)), 'THU 2 JUL 2026')
  setLanguageChoice('pt-PT')
  assert.equal(fmtDowDayYear(new Date(2026, 6, 2)), 'QUI 2 JUL 2026')
})

test('a month heading is written the way the language writes it, starting upper case', () => {
  assert.equal(fmtMonthYear(new Date(2026, 11, 1)), 'December 2026')
  setLanguageChoice('nl')
  assert.equal(fmtMonthYear(new Date(2026, 11, 1)), 'December 2026')
  setLanguageChoice('pt-PT')
  assert.equal(fmtMonthYear(new Date(2026, 11, 1)), 'Dezembro de 2026')
})

test('a weekday on the calendar is one letter or three, in the language', () => {
  const week = Array.from({ length: 7 }, (_, i) => new Date(2026, 11, 7 + i)) // Monday first
  assert.deepEqual(week.map((d) => weekdayName(d, 'narrow')), ['M', 'T', 'W', 'T', 'F', 'S', 'S'])
  assert.deepEqual(week.map((d) => weekdayName(d, 'short')), ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'])
  setLanguageChoice('pt-PT')
  assert.deepEqual(week.map((d) => weekdayName(d, 'narrow')), ['S', 'T', 'Q', 'Q', 'S', 'S', 'D'])
  assert.deepEqual(week.map((d) => weekdayName(d, 'short')), ['SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SÁB', 'DOM'])
})

// ── how long ago ──

test('something recent is told in minutes, hours, then days', () => {
  setNow('2026-12-10T12:00:00Z')
  assert.equal(relTime('2026-12-10T11:59:30Z'), 'now')
  assert.equal(relTime('2026-12-10T11:55:00Z'), '5m ago')
  assert.equal(relTime('2026-12-10T11:00:01Z'), '59m ago')
  assert.equal(relTime('2026-12-10T11:00:00Z'), '1h ago')
  assert.equal(relTime('2026-12-09T12:00:01Z'), '23h ago')
  assert.equal(relTime('2026-12-09T12:00:00Z'), '1d ago')
  assert.equal(relTime('2026-11-11T12:00:00Z'), '29d ago')
})

test('something a month old or more is told by its date', () => {
  setNow('2026-12-10T12:00:00Z')
  assert.equal(relTime('2026-11-10T12:00:00Z'), '10 NOV')
  assert.equal(relTime('2026-03-01T12:00:00Z'), '1 MAR')
})

test('a moment the server puts slightly ahead of this clock is "now"', () => {
  setNow('2026-12-10T12:00:00Z')
  assert.equal(relTime('2026-12-10T12:00:20Z'), 'now')
})

test('what never happened is "never"', () => {
  assert.equal(relTime(null), 'never')
  assert.equal(relTime(undefined), 'never')
  assert.equal(relTime('not a date'), 'never')
})

test('how long ago is said in the language', () => {
  setNow('2026-12-10T12:00:00Z')
  for (const [language, catalog] of [
    ['nl', nl],
    ['pt-PT', ptPT],
  ] as const) {
    setLanguageChoice(language)
    const said = relTime('2026-12-10T11:55:00Z')
    assert.equal(said, catalog.strings['{n}m ago'].replace('{n}', '5'))
    assert.notEqual(said, '5m ago')
    assert.equal(relTime(null), catalog.strings.never)
  }
})

// ── calendar keys ──

test('a date key is the local day, padded', () => {
  assert.equal(toDateKey(new Date(2026, 0, 5)), '2026-01-05')
  assert.equal(toDateKey(new Date(2026, 10, 30, 23, 59)), '2026-11-30')
})

test('a date key is the day here, not the day in UTC', () => {
  // New Year's Eve, half past ten in the evening. UTC is in the new year.
  assert.equal(toDateKey(new Date('2027-01-01T03:30:00Z')), '2026-12-31')
  setNow('2027-01-01T03:30:00Z')
  assert.equal(todayKey(), '2026-12-31')
})

// ── adding days ──

test('adding days crosses months, years and leap days', () => {
  assert.equal(toDateKey(addDays(new Date(2026, 0, 31), 1)), '2026-02-01')
  assert.equal(toDateKey(addDays(new Date(2026, 11, 31), 1)), '2027-01-01')
  assert.equal(toDateKey(addDays(new Date(2027, 0, 1), -1)), '2026-12-31')
  assert.equal(toDateKey(addDays(new Date(2027, 1, 28), 1)), '2027-03-01')
  assert.equal(toDateKey(addDays(new Date(2028, 1, 28), 1)), '2028-02-29')
  assert.equal(toDateKey(addDays(new Date(2026, 5, 15), 0)), '2026-06-15')
  assert.equal(toDateKey(addDays(new Date(2026, 5, 15), -14)), '2026-06-01')
})

test('adding days leaves the date it was given alone', () => {
  const day = new Date(2026, 5, 15, 9, 30)
  addDays(day, 7)
  assert.equal(day.getTime(), new Date(2026, 5, 15, 9, 30).getTime())
})

test('adding a day keeps the time of day when the clocks change', () => {
  // The day before the clocks go forward: the next day is 23 hours long.
  const next = addDays(new Date(2026, 2, 7, 9, 0), 1)
  assert.equal(toDateKey(next), '2026-03-08')
  assert.equal(next.getHours(), 9)
  // And the day they go back is 25.
  const later = addDays(new Date(2026, 10, 1, 0, 0), 1)
  assert.equal(toDateKey(later), '2026-11-02')
  assert.equal(later.getHours(), 0)
})

test('stepping through a year a day at a time meets every day once', () => {
  const keys: string[] = []
  for (let d = new Date(2026, 0, 1); d.getFullYear() === 2026; d = addDays(d, 1)) keys.push(toDateKey(d))
  assert.equal(keys.length, 365)
  assert.equal(new Set(keys).size, 365)
  assert.equal(keys[0], '2026-01-01')
  assert.equal(keys[66], '2026-03-08')
  assert.equal(keys[364], '2026-12-31')
})

// ── the first day of the week ──

test('a week starts on Monday unless told otherwise', () => {
  // Wednesday 9 December 2026.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 9))), '2026-12-07')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 9), 'monday')), '2026-12-07')
  // The Monday itself, and the Sunday that closes the week.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 7))), '2026-12-07')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 13))), '2026-12-07')
  // The Monday after starts the next one.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 14))), '2026-12-14')
})

test('a week can start on Sunday', () => {
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 9), 'sunday')), '2026-12-06')
  // The Sunday itself, and the Saturday that closes the week.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 6), 'sunday')), '2026-12-06')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 12), 'sunday')), '2026-12-06')
  // A Monday belongs to the week that began the day before.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 7), 'sunday')), '2026-12-06')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 13), 'sunday')), '2026-12-13')
})

test('the first week of a year starts in the year before', () => {
  // Friday 1 January 2027.
  assert.equal(toDateKey(startOfWeek(new Date(2027, 0, 1), 'monday')), '2026-12-28')
  assert.equal(toDateKey(startOfWeek(new Date(2027, 0, 1), 'sunday')), '2026-12-27')
  // Saturday 1 January 2028, after a leap-free December.
  assert.equal(toDateKey(startOfWeek(new Date(2028, 0, 1), 'monday')), '2027-12-27')
  assert.equal(toDateKey(startOfWeek(new Date(2028, 0, 1), 'sunday')), '2027-12-26')
  // Thursday 31 December 2026 is in the same week as that 1 January.
  assert.equal(toDateKey(startOfWeek(new Date(2026, 11, 31), 'monday')), '2026-12-28')
})

test('the start of a week is midnight, whatever the time of day it is asked at', () => {
  const start = startOfWeek(new Date(2026, 11, 9, 23, 59, 59))
  assert.equal(start.getTime(), new Date(2026, 11, 7).getTime())
  const asked = new Date(2026, 11, 9, 23, 59, 59)
  startOfWeek(asked)
  assert.equal(asked.getTime(), new Date(2026, 11, 9, 23, 59, 59).getTime())
})

test('the week of a clock change starts on the right day', () => {
  // Sunday 8 March 2026, in the afternoon: the clocks went forward that night.
  const spring = new Date(2026, 2, 8, 15, 0)
  assert.equal(toDateKey(startOfWeek(spring, 'monday')), '2026-03-02')
  assert.equal(startOfWeek(spring, 'sunday').getTime(), new Date(2026, 2, 8).getTime())
  assert.equal(toDateKey(startOfWeek(new Date(2026, 2, 9), 'monday')), '2026-03-09')
  assert.equal(toDateKey(startOfWeek(new Date(2026, 2, 14, 23, 30), 'sunday')), '2026-03-08')
  // Sunday 1 November 2026: the clocks went back.
  const autumn = new Date(2026, 10, 1, 12, 0)
  assert.equal(toDateKey(startOfWeek(autumn, 'monday')), '2026-10-26')
  assert.equal(startOfWeek(autumn, 'sunday').getTime(), new Date(2026, 10, 1).getTime())
  assert.equal(toDateKey(startOfWeek(new Date(2026, 10, 2), 'sunday')), '2026-11-01')
})

test('every day of two years is in a week that starts on the chosen weekday, at most six days back', () => {
  for (const [weekStart, weekday] of [
    ['monday', MONDAY],
    ['sunday', SUNDAY],
  ] as const) {
    const wrong: string[] = []
    for (let d = new Date(2026, 0, 1, 18, 0); d.getFullYear() < 2028; d = addDays(d, 1)) {
      const start = startOfWeek(d, weekStart)
      const week = Array.from({ length: 7 }, (_, i) => toDateKey(addDays(start, i)))
      if (start.getDay() !== weekday || start.getHours() !== 0 || !week.includes(toDateKey(d))) wrong.push(toDateKey(d))
    }
    assert.deepEqual(wrong, [], `weeks starting on ${weekStart}`)
  }
})

test('a day of another year says which', async () => {
  const { fmtDayPast } = await import('../src/lib/format.ts')
  const year = new Date().getFullYear()
  assert.equal(fmtDayPast(`${year}-02-17`), '17 FEB')
  assert.equal(fmtDayPast('2019-02-17'), '17 FEB 2019')
  assert.equal(fmtDayPast(null), '—')
})
