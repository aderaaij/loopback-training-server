/*
 * lib/elevation.ts: the climb the watch saved with a workout.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { climbUnit, fmtClimb, watchClimb } from '../src/lib/elevation'
import { setLanguageChoice } from '../src/lib/language'

beforeEach(() => setLanguageChoice('en'))

const climb = (text: unknown) => watchClimb({ HKElevationAscended: text })

test('the watch’s climb is read with its unit', () => {
  assert.equal(climb('0 cm'), 0)
  assert.equal(climb('124.6 m'), 124.6)
  assert.ok(Math.abs(climb('12460 cm')! - 124.6) < 1e-9)
  assert.ok(Math.abs(climb('100 ft')! - 30.48) < 1e-9)
  assert.equal(climb('1.5e+06 cm'), 15000)
})

test('what cannot be read is no climb, never a guess', () => {
  for (const text of ['124.6', '124,6 m', '-5 m', 'NaN m', '1e999 m', '5 degF', '5 toString', '', 1246, null, undefined]) {
    assert.equal(climb(text), null, String(text))
  }
  for (const metadata of [undefined, null, {}, 'text', 3]) assert.equal(watchClimb(metadata), null)
})

test('it is shown in the athlete’s units, whole', () => {
  assert.equal(`${fmtClimb(124.6, 'metric')} ${climbUnit('metric')}`, '125 m')
  assert.equal(`${fmtClimb(124.6, 'imperial')} ${climbUnit('imperial')}`, '409 ft')
})
