/*
 * lib/workoutExtras.ts: what was taken during a workout, in words.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language'
import type { FuelEntry } from '../src/lib/types'
import { fuelFigures, fuelPlace } from '../src/lib/workoutExtras'

const gel: FuelEntry = {
  id: 'e',
  name: 'Caffeine gel',
  kind: 'gel',
  volumeMl: null,
  carbsG: 30,
  caffeineMg: 100,
  atDistance: 5000,
}

beforeEach(() => setLanguageChoice('en'))

test('only the figures that were logged are named', () => {
  assert.equal(fuelFigures(gel), '30 g carbs · 100 mg caffeine')
  assert.equal(fuelFigures({ volumeMl: 500, carbsG: 22.5, caffeineMg: 0 }), '500 ml · 22.5 g carbs')
  assert.equal(fuelFigures({ volumeMl: null, carbsG: null, caffeineMg: null }), '')
})

test('where it was taken is in the athlete’s units, and left out when unknown', () => {
  assert.equal(fuelPlace(gel, 'metric'), 'at 5 km')
  assert.equal(fuelPlace(gel, 'imperial'), 'at 3.1 mi')
  assert.equal(fuelPlace({ ...gel, atDistance: 0 }, 'metric'), 'at 0 km')
  assert.equal(fuelPlace({ ...gel, atDistance: null }, 'metric'), null)
})
