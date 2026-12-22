/*
 * lib/usualRange.ts: where the athlete's usual range goes on a chart, and the
 * line of text under it.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language.ts'
import type { MetricUsual, MetricsUsual } from '../src/lib/types.ts'
import { chartDomain, inHalf, usualBand, usualText } from '../src/lib/usualRange.ts'

beforeEach(() => setLanguageChoice('en'))

function metric(over: { mean?: number | null; low?: number | null; high?: number | null; readings?: number } = {}): MetricUsual {
  const { mean = 54, low = 50, high = 56, readings = 20 } = over
  return {
    unit: 'bpm',
    status: mean != null && low != null ? 'ok' : 'not_enough_readings',
    recent: { mean, readings: mean == null ? 0 : 7 },
    usual: { median: low == null ? null : 53, spread: low == null ? null : 3, low, high, readings },
    difference: null,
  }
}

const answer = (m: MetricUsual): MetricsUsual => ({
  timezone: 'UTC',
  recent: { start_date: '2026-12-03', end_date: '2026-12-09', days: 7, min_readings: 3 },
  usual: { start_date: '2026-11-05', end_date: '2026-12-02', days: 28, min_readings: 7 },
  metrics: { resting_heart_rate: m },
})

test('the band starts where its four weeks start, or at the first day after that', () => {
  const days = [{ date: '2026-10-01' }, { date: '2026-11-04' }, { date: '2026-11-07' }, { date: '2026-12-10' }]
  assert.deepEqual(usualBand(days, answer(metric()), 'resting_heart_rate'), { from: 2, low: 50, high: 56 })
  assert.equal(usualBand(days.slice(2), answer(metric()), 'resting_heart_rate')?.from, 0)
})

test('no band without a range, for a metric that is not there, or on days before it', () => {
  const days = [{ date: '2026-12-01' }]
  assert.equal(usualBand(days, undefined, 'resting_heart_rate'), null)
  assert.equal(usualBand(days, answer(metric({ low: null, high: null })), 'resting_heart_rate'), null)
  assert.equal(usualBand(days, answer(metric()), 'hrv_sdnn'), null)
  assert.equal(usualBand([{ date: '2026-10-01' }], answer(metric()), 'resting_heart_rate'), null)
})

test('the chart holds the readings and the whole band', () => {
  assert.deepEqual(chartDomain([52, null, 60], { from: 0, low: 49, high: 55 }), { min: 49, max: 60 })
  assert.deepEqual(chartDomain([52, 60], null), { min: 52, max: 60 })
  assert.deepEqual(chartDomain([null], { from: 0, low: 49, high: 55 }), {})
})

test('two metrics in one chart each keep to a half of it', () => {
  // The line's own range is the upper or the lower 1 / 2.2 of the domain.
  assert.deepEqual(inHalf({ min: 50, max: 60 }, 'upper'), { min: 38, max: 60 })
  assert.deepEqual(inHalf({ min: 50, max: 60 }, 'lower'), { min: 50, max: 72 })
  assert.deepEqual(inHalf({ min: 50, max: 50 }, 'lower'), { min: 50, max: 51.2 })
  assert.deepEqual(inHalf({}, 'upper'), {})
})

test('the text says as much as there are figures for', () => {
  const whole = (v: number) => String(Math.round(v))
  assert.equal(usualText(metric(), whole, 'bpm'), 'Last 7 days 54 · usual 50–56 bpm')
  assert.equal(usualText(metric({ mean: null }), whole, 'bpm'), 'Usual 50–56 bpm')
  assert.equal(usualText(metric({ low: null, high: null, readings: 5 }), whole, 'bpm'), 'Not enough readings yet for your usual range')
  assert.equal(usualText(metric({ mean: null, low: null, high: null, readings: 0 }), whole, 'bpm'), null)
  assert.equal(usualText(undefined, whole, 'bpm'), null)
})
