/*
 * lib/planGoals.ts: which goals a plan's page lists as races and which as
 * goals.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { splitRaceGoals } from '../src/lib/planGoals'
import type { PlanRace } from '../src/lib/types'

const half: PlanRace = { name: 'Harbour Half', date: '2027-02-07', priority: 'A' }
const tenK: PlanRace = { name: 'Riverside 10K', date: '2027-01-10', priority: 'B' }

test('a race goal shows as its race, with what else it says', () => {
  const goals = [
    { type: 'race', name: 'Harbour Half', race_date: '2027-02-07', priority: 'A', target_time: '1:55:00' },
    { type: 'weekly_volume', target: 30, unit: 'km' },
  ]
  const split = splitRaceGoals(goals, [half])
  assert.deepEqual(split.races, [{ race: half, details: [['target_time', '1:55:00']] }])
  assert.deepEqual(split.goals, [goals[1]])
})

test('races written the older way show although the goals list has none', () => {
  // goals as an object never reaches the list; the server still found them.
  const split = splitRaceGoals([], [tenK, half])
  assert.deepEqual(
    split.races.map((line) => line.race.name),
    ['Riverside 10K', 'Harbour Half'],
  )
  assert.deepEqual(split.races[0].details, [])
})

test('a race goal the server could not read stays a goal', () => {
  const goals = [{ type: 'race', name: 'Some day', race_date: 'soon' }]
  const split = splitRaceGoals(goals, [])
  assert.deepEqual(split.races, [])
  assert.deepEqual(split.goals, goals)
})

test('without the list of races every goal stays a goal', () => {
  const goals = [{ type: 'race', race_date: '2027-02-07' }, 'Run three times a week']
  assert.deepEqual(splitRaceGoals(goals, undefined), { races: [], goals })
})
