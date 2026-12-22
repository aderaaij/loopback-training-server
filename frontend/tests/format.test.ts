/*
 * lib/format.ts, the part that is not about dates: durations, distance, pace,
 * weight and plain numbers, in metric and imperial, and in each language's
 * number format. The dates are in dates.test.ts.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import {
  clientLabel,
  convertGoalTarget,
  distanceShortUnit,
  distanceUnit,
  distanceValue,
  fmtBytes,
  fmtDistance,
  fmtDuration,
  fmtDurationLong,
  fmtHoursMinutes,
  fmtKcal,
  fmtKm,
  fmtNumber,
  fmtNumberUpTo,
  fmtPace,
  fmtPaceWithUnit,
  fmtTemperature,
  fmtWeight,
  goalMeters,
  kmDisplay,
  paceOf,
  paceUnit,
  toMeters,
  weightUnit,
  weightValue,
} from '../src/lib/format.ts'
import { setLanguageChoice } from '../src/lib/language.ts'

const MILE = 1609.344

// Left alone, the language follows the machine the tests run on.
beforeEach(() => setLanguageChoice('en'))

// ── durations ──

test('a duration under an hour is minutes and seconds', () => {
  assert.equal(fmtDuration(0), '0:00')
  assert.equal(fmtDuration(59), '0:59')
  assert.equal(fmtDuration(60), '1:00')
  assert.equal(fmtDuration(754), '12:34')
})

test('a duration of an hour or more leads with the hours', () => {
  assert.equal(fmtDuration(3600), '1:00:00')
  assert.equal(fmtDuration(3661), '1:01:01')
  assert.equal(fmtDuration(4 * 3600 + 5 * 60 + 9), '4:05:09')
})

test('a duration is rounded as a whole, so there is never a ":60"', () => {
  assert.equal(fmtDuration(59.6), '1:00')
  assert.equal(fmtDuration(3599.5), '1:00:00')
  assert.equal(fmtDuration(125.4), '2:05')
})

test('a long duration is minutes, then hours and minutes', () => {
  assert.equal(fmtDurationLong(0), '0 min')
  assert.equal(fmtDurationLong(45 * 60), '45 min')
  assert.equal(fmtDurationLong(3600), '1 h')
  assert.equal(fmtDurationLong(65 * 60), '1h 05m')
  assert.equal(fmtDurationLong(150 * 60), '2h 30m')
  // 59.5 minutes is an hour, not "60 min".
  assert.equal(fmtDurationLong(3570), '1 h')
})

test('sleep is hours and minutes, without seconds', () => {
  assert.equal(fmtHoursMinutes(6 * 3600 + 42 * 60), '6:42')
  assert.equal(fmtHoursMinutes(5 * 60), '0:05')
  assert.equal(fmtHoursMinutes(8 * 3600), '8:00')
  assert.equal(fmtHoursMinutes(3570), '1:00')
})

test('a duration that is missing or not a number shows a dash', () => {
  for (const fmt of [fmtDuration, fmtDurationLong, fmtHoursMinutes]) {
    assert.equal(fmt(null), '—')
    assert.equal(fmt(undefined), '—')
    assert.equal(fmt(Number.NaN), '—')
    assert.equal(fmt(Number.POSITIVE_INFINITY), '—')
  }
})

// ── distance ──

test('units have their labels', () => {
  assert.equal(distanceUnit('metric'), 'km')
  assert.equal(distanceUnit('imperial'), 'mi')
  assert.equal(paceUnit('metric'), '/km')
  assert.equal(paceUnit('imperial'), '/mi')
  assert.equal(weightUnit('metric'), 'kg')
  assert.equal(weightUnit('imperial'), 'lb')
  // "12k" but "7.5 mi": the short metric label sits against the number.
  assert.equal(`12${distanceShortUnit('metric')}`, '12k')
  assert.equal(`7.5${distanceShortUnit('imperial')}`, '7.5 mi')
})

test('meters become kilometers, or miles on imperial', () => {
  assert.equal(distanceValue(10_000, 'metric'), 10)
  assert.equal(distanceValue(MILE, 'imperial'), 1)
  assert.equal(distanceValue(10 * MILE, 'imperial'), 10)
})

test('a distance shows two decimals and its unit', () => {
  assert.equal(fmtDistance(8100, 'metric'), '8.10 km')
  assert.equal(fmtDistance(0, 'metric'), '0.00 km')
  assert.equal(fmtDistance(5 * MILE, 'imperial'), '5.00 mi')
  assert.equal(fmtDistance(10_000, 'imperial'), '6.21 mi')
})

test('a distance takes the number of decimals it is asked for', () => {
  assert.equal(fmtDistance(5000, 'metric', 1), '5.0 km')
  assert.equal(fmtDistance(21_097, 'metric', 0), '21 km')
  // A marathon is 42.2 km, or 26.2 miles.
  assert.equal(fmtDistance(42_195, 'metric', 1), '42.2 km')
  assert.equal(fmtDistance(42_195, 'imperial', 1), '26.2 mi')
})

test('a missing distance shows a dash', () => {
  assert.equal(fmtDistance(null, 'metric'), '—')
  assert.equal(fmtDistance(undefined, 'imperial'), '—')
  assert.equal(fmtDistance(Number.NaN, 'metric'), '—')
})

test('kilometers from a plan stay kilometers, or become miles, to one decimal', () => {
  assert.equal(kmDisplay(20, 'metric'), 20)
  assert.equal(kmDisplay(20, 'imperial'), 12.4)
  assert.equal(kmDisplay(42.195, 'metric'), 42.2)
  assert.equal(kmDisplay(42.195, 'imperial'), 26.2)
})

test('a goal written in kilometers or miles is read in meters', () => {
  assert.equal(toMeters(5, 'km'), 5000)
  assert.equal(toMeters(5, 'kilometers'), 5000)
  assert.equal(toMeters(5, 'kilometres'), 5000)
  assert.equal(toMeters(3, 'mi'), 3 * MILE)
  assert.equal(toMeters(3, 'miles'), 3 * MILE)
  assert.equal(toMeters(1, 'mile'), MILE)
  // As a person or a coach may have typed it.
  assert.equal(toMeters(5, ' KM '), 5000)
  assert.equal(toMeters(3, 'Miles'), 3 * MILE)
})

test('a goal in meters, or in something that is no distance, is not converted', () => {
  assert.equal(toMeters(400, 'meters'), null)
  assert.equal(toMeters(400, undefined), null)
  assert.equal(toMeters(30, 'minutes'), null)
  assert.equal(goalMeters(400, 'meters'), 400)
  assert.equal(goalMeters(400, undefined), 400)
  assert.equal(goalMeters(5, 'km'), 5000)
  // A 3-mile run is 4.8 km, not 3 m.
  assert.equal(goalMeters(3, 'miles'), 3 * MILE)
})

test('a plan goal follows the display units when it is a distance', () => {
  assert.deepEqual(convertGoalTarget(20, 'km', 'metric'), { target: 20, unit: 'km' })
  assert.deepEqual(convertGoalTarget(20, 'km', 'imperial'), { target: 12.4, unit: 'mi' })
  assert.deepEqual(convertGoalTarget(10, 'miles', 'imperial'), { target: 10, unit: 'mi' })
  assert.deepEqual(convertGoalTarget(10, 'miles', 'metric'), { target: 16.1, unit: 'km' })
})

test('a plan goal that is not a distance comes back as it was', () => {
  assert.deepEqual(convertGoalTarget(4, 'sessions', 'imperial'), { target: 4, unit: 'sessions' })
  assert.deepEqual(convertGoalTarget(45, 'minutes', 'imperial'), { target: 45, unit: 'minutes' })
})

// ── weight ──

test('weight is kilograms, or pounds on imperial', () => {
  assert.equal(fmtWeight(63.1, 'metric'), '63.1 kg')
  assert.equal(fmtWeight(63.1, 'imperial'), '139.1 lb')
  assert.equal(fmtWeight(70, 'metric', 0), '70 kg')
  assert.equal(weightValue(80, 'metric'), 80)
  assert.ok(Math.abs(weightValue(100, 'imperial') - 220.462) < 0.001)
  assert.equal(fmtWeight(null, 'metric'), '—')
  assert.equal(fmtWeight(undefined, 'imperial'), '—')
})

// ── pace ──

test('pace is minutes and seconds per kilometer, or per mile on imperial', () => {
  assert.equal(fmtPace(389, 'metric'), '6:29')
  assert.equal(fmtPace(389, 'imperial'), '10:26')
  assert.equal(fmtPace(300, 'metric'), '5:00')
  assert.equal(fmtPace(300, 'imperial'), '8:03')
  assert.equal(fmtPace(185, 'metric'), '3:05')
})

test('pace rounds up into the next minute instead of showing ":60"', () => {
  assert.equal(fmtPace(359.6, 'metric'), '6:00')
  assert.equal(fmtPace(359.4, 'metric'), '5:59')
  // 599.7 seconds per mile.
  assert.equal(fmtPace(599.7 / (MILE / 1000), 'imperial'), '10:00')
})

test('a pace that cannot be one shows a dash', () => {
  assert.equal(fmtPace(null, 'metric'), '—')
  assert.equal(fmtPace(undefined, 'metric'), '—')
  assert.equal(fmtPace(0, 'metric'), '—')
  assert.equal(fmtPace(-300, 'metric'), '—')
  assert.equal(fmtPace(Number.NaN, 'imperial'), '—')
  assert.equal(fmtPace(Number.POSITIVE_INFINITY, 'imperial'), '—')
})

test('pace can carry its unit', () => {
  assert.equal(fmtPaceWithUnit(389, 'metric'), '6:29 /km')
  assert.equal(fmtPaceWithUnit(389, 'imperial'), '10:26 /mi')
})

test('pace is worked out from time and distance, in seconds per kilometer', () => {
  assert.equal(paceOf(1500, 5000), 300)
  assert.equal(paceOf(3600, 10_000), 360)
  // 25:00 for 5 km reads 5:00 per km and 8:03 per mile.
  assert.equal(fmtPace(paceOf(1500, 5000), 'metric'), '5:00')
  assert.equal(fmtPace(paceOf(1500, 5000), 'imperial'), '8:03')
})

test('there is no pace without time, without distance, or over less than 100 m', () => {
  assert.equal(paceOf(null, 5000), null)
  assert.equal(paceOf(1500, null), null)
  assert.equal(paceOf(0, 5000), null)
  assert.equal(paceOf(1500, 0), null)
  assert.equal(paceOf(30, 99), null)
  assert.equal(paceOf(30, 100), 300)
})

// ── numbers, per language ──

test('English numbers take a point, and a thousands comma only when asked', () => {
  assert.equal(fmtNumber(7), '7')
  assert.equal(fmtNumber(5.254, 2), '5.25')
  assert.equal(fmtNumber(5, 2), '5.00')
  assert.equal(fmtNumber(1234.56, 1), '1234.6')
  assert.equal(fmtNumber(1234.56, 1, true), '1,234.6')
})

test('Dutch numbers take a comma, and a thousands point only when asked', () => {
  setLanguageChoice('nl')
  assert.equal(fmtNumber(5.254, 2), '5,25')
  assert.equal(fmtNumber(1234.56, 1), '1234,6')
  assert.equal(fmtNumber(1234.56, 1, true), '1.234,6')
  assert.equal(fmtDistance(8100, 'metric'), '8,10 km')
  assert.equal(fmtDistance(5 * MILE, 'imperial'), '5,00 mi')
  assert.equal(fmtWeight(63.1, 'metric'), '63,1 kg')
})

test('Portuguese numbers take a comma', () => {
  setLanguageChoice('pt-PT')
  assert.equal(fmtNumber(5.254, 2), '5,25')
  assert.equal(fmtDistance(8100, 'metric'), '8,10 km')
  assert.equal(fmtWeight(63.1, 'imperial'), '139,1 lb')
})

test('a plan distance has a decimal only when it needs one', () => {
  assert.equal(fmtKm(20, 'metric'), '20')
  assert.equal(fmtKm(20.46, 'metric'), '20.5')
  assert.equal(fmtKm(10, 'imperial'), '6.2')
  setLanguageChoice('pt-PT')
  assert.equal(fmtKm(20.46, 'metric'), '20,5')
})

test('a number somebody else wrote keeps the decimals it has', () => {
  assert.equal(fmtNumberUpTo(32), '32')
  assert.equal(fmtNumberUpTo(21.1), '21.1')
  assert.equal(fmtNumberUpTo(4.75), '4.75')
  assert.equal(fmtNumberUpTo(1234.5), '1234.5')
  // Not the noise of a sum: 0.1 + 0.2 is 0.30000000000000004.
  assert.equal(fmtNumberUpTo(0.1 + 0.2), '0.3')
  assert.equal(fmtNumberUpTo(4.75, 1), '4.8')
  setLanguageChoice('pt-PT')
  assert.equal(fmtNumberUpTo(4.75), '4,75')
})

test("a goal's target keeps its decimals when its unit is not a distance", () => {
  // A plan's page shows a goal through these two (fmtGoal in PlanDetail.tsx).
  const shown = (target: number, unit: string) => {
    const converted = convertGoalTarget(target, unit, 'metric')
    return `${fmtNumberUpTo(converted.target)} ${converted.unit}`
  }
  assert.equal(shown(4.75, 'min/km'), '4.75 min/km')
  assert.equal(shown(90, 'min'), '90 min')
  assert.equal(shown(32, 'km'), '32 km')
  assert.equal(shown(42.195, 'km'), '42.2 km')
})

test('times keep their colon in every language', () => {
  for (const language of ['nl', 'pt-PT'] as const) {
    setLanguageChoice(language)
    assert.equal(fmtPace(389, 'metric'), '6:29')
    assert.equal(fmtDuration(3661), '1:01:01')
    assert.equal(fmtHoursMinutes(6 * 3600 + 42 * 60), '6:42')
  }
})

test('energy is whole kilocalories with a thousands separator', () => {
  assert.equal(fmtKcal(2345.4), '2,345 kcal')
  assert.equal(fmtKcal(480), '480 kcal')
  assert.equal(fmtKcal(999.5), '1,000 kcal')
  assert.equal(fmtKcal(null), '—')
  setLanguageChoice('nl')
  assert.equal(fmtKcal(2345.4), '2.345 kcal')
})

// ── the System and token screens ──

test('a size in bytes picks the unit that keeps the number short', () => {
  assert.equal(fmtBytes(0), '0 B')
  assert.equal(fmtBytes(1023), '1023 B')
  assert.equal(fmtBytes(1024), '1.0 KB')
  assert.equal(fmtBytes(1536), '1.5 KB')
  assert.equal(fmtBytes(5 * 1024 ** 2), '5.0 MB')
  assert.equal(fmtBytes(2.5 * 1024 ** 3), '2.5 GB')
  assert.equal(fmtBytes(3 * 1024 ** 4), '3.0 TB')
  assert.equal(fmtBytes(null), '—')
  assert.equal(fmtBytes(undefined), '—')
})

test('a size of 100 or more in its unit drops the decimal', () => {
  assert.equal(fmtBytes(99.5 * 1024), '99.5 KB')
  assert.equal(fmtBytes(150 * 1024), '150 KB')
  assert.equal(fmtBytes(512 * 1024 ** 2), '512 MB')
})

test('a size past terabytes stays in terabytes', () => {
  assert.equal(fmtBytes(2048 * 1024 ** 4), '2048 TB')
})

test('a token names the client that last used it', () => {
  assert.equal(clientLabel('Loopback-iOS/1.0'), 'Loopback iOS 1.0')
  assert.equal(clientLabel('loopback-ios/1.2.3 (build 25)'), 'Loopback iOS 1.2.3')
  assert.equal(
    clientLabel('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15'),
    'browser',
  )
  // The product, without its version.
  assert.equal(clientLabel('python-httpx/0.28.1'), 'python-httpx')
  assert.equal(clientLabel('curl/8.7.1'), 'curl')
  assert.equal(clientLabel('a-client-with-a-name-far-too-long-for-one-line/2.0'), 'a-client-with-a-name-far')
})

test('a token that was never used names no client', () => {
  assert.equal(clientLabel(null), null)
  assert.equal(clientLabel(undefined), null)
  assert.equal(clientLabel(''), null)
})

test('a temperature is in Fahrenheit for somebody on miles', () => {
  assert.equal(fmtTemperature(36.24, 'metric'), '36.2 °C')
  assert.equal(fmtTemperature(36.24, 'imperial'), '97.2 °F')
  assert.equal(fmtTemperature(null, 'metric'), '—')
})
