/*
 * lib/planSummary.ts: what a finished plan's page says about its goals.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language'
import { fmtTotalDistance, goalMeasured, goalState, goalTitle, isPlanClosed } from '../src/lib/planSummary'
import type { PlanSummaryGoal } from '../src/lib/types'

beforeEach(() => setLanguageChoice('en'))

const goal = (over: Partial<PlanSummaryGoal>): PlanSummaryGoal => ({
  position: 1,
  type: 'weekly_volume',
  target: 26,
  unit: 'km',
  description: null,
  measured: null,
  outcome: null,
  ...over,
})

test('a plan is over by its status', () => {
  for (const status of ['completed', 'archived', 'abandoned']) assert.equal(isPlanClosed(status), true)
  for (const status of ['active', 'upcoming']) assert.equal(isPlanClosed(status), false)
})

test('a target that was reached is met, whatever the verdict', () => {
  const measured = { actual: 28, met: true, week: 4 }
  assert.equal(goalState(goal({ measured })), 'met')
  assert.equal(goalState(goal({ measured, outcome: { outcome: 'missed', note: null } })), 'met')
})

test('a target that was not reached takes the coach’s verdict, else is missed', () => {
  const measured = { actual: 25, met: false, week: 5 }
  assert.equal(goalState(goal({ measured })), 'missed')
  assert.equal(goalState(goal({ measured, outcome: { outcome: 'partly', note: null } })), 'partly')
})

test('a goal nothing speaks to has no state', () => {
  assert.equal(goalState(goal({ type: 'habit' })), null)
  assert.equal(goalState(goal({ type: 'habit', outcome: { outcome: 'met', note: null } })), 'met')
})

test('the week a target was reached is not said to be the week of the best', () => {
  // Week 4 was 26 km, and the 28 km came in week 6.
  const met = goal({ measured: { actual: 28, met: true, week: 4 } })
  assert.equal(goalMeasured(met, 'metric'), 'Reached in week 4 · best 28 km')
  const missed = goal({ measured: { actual: 24.5, met: false, week: 5 } })
  assert.equal(goalMeasured(missed, 'metric'), 'Best 24.5 km, in week 5')
  assert.equal(goalMeasured(goal({}), 'metric'), null)
})

test('goals read in the athlete’s unit', () => {
  assert.equal(goalTitle(goal({}), 'metric'), 'Distance in a week: 26 km')
  assert.equal(goalTitle(goal({}), 'imperial'), 'Distance in a week: 16.2 mi')
  assert.equal(goalTitle(goal({ type: 'frequency', target: 1, unit: 'runs' }), 'metric'), 'Workouts in a week: 1 workout')
})

test('any other goal reads as the coach worded it', () => {
  const habit = goal({ type: 'habit', target: null, unit: null, description: 'A run in every week' })
  assert.equal(goalTitle(habit, 'metric'), 'A run in every week')
  assert.equal(goalTitle({ ...habit, type: 'race_time', description: null, target: '1:55:00' }, 'metric'), 'Race time: 1:55:00')
})

test('a total drops its decimal from 100 km', () => {
  assert.equal(fmtTotalDistance(151_000, 'metric'), '151 km')
  assert.equal(fmtTotalDistance(82_440, 'metric'), '82.4 km')
})
