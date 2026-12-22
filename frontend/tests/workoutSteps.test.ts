/*
 * lib/workoutSteps.ts: the words of a structured session's steps on the
 * workout page. Whether a step was inside its target is the server's to say.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language'
import type { WorkoutStep, WorkoutSteps } from '../src/lib/types'
import {
  hasStepsToShow,
  heartRateTarget,
  paceTarget,
  stepDistance,
  stepGoal,
  stepName,
  stepResult,
  unmatchedNote,
} from '../src/lib/workoutSteps'

const target = { type: 'speed', min: 3.226, max: 3.39, zone: null, pace_fast: 295, pace_slow: 310 }
const rep: WorkoutStep = {
  role: 'work',
  block: 1,
  repeat: 3,
  repeats: 6,
  goal: { type: 'distance', value: 800 },
  target,
  state: 'done',
  activity_type: 'running',
  started_at: '2026-09-02T06:45:00Z',
  distance: 803,
  duration: 243,
  pace: 302.6,
  average_heart_rate: 168,
  in_target: true,
  off_target: null,
}
const recorded: WorkoutStep = { ...rep, role: null, goal: null, target: null, state: null, in_target: null }
const data = (steps: WorkoutStep[], reason: string | null = null): WorkoutSteps => ({
  workout_id: 'w',
  matched: reason === null,
  reason,
  session_id: null,
  session_name: null,
  steps,
})

beforeEach(() => setLanguageChoice('en'))

test('a rep says which one it is, a lone step does not', () => {
  assert.equal(stepName(rep, 6), 'Rep 3 of 6')
  assert.equal(stepName({ ...rep, repeat: 1, repeats: 1 }, 2), 'Work')
  assert.equal(stepName({ ...rep, role: 'recovery' }, 7), 'Rest')
  assert.equal(stepName({ ...rep, role: 'warmup' }, 1), 'Warm-up')
  // Nobody knows what it was: its place in the run, not a guess.
  assert.equal(stepName(recorded, 4), 'Step 4')
})

test('goals and distances are in the athlete’s units', () => {
  assert.equal(stepGoal(rep, 'metric'), '800 m')
  assert.equal(stepGoal(rep, 'imperial'), '0.5 mi')
  assert.equal(stepGoal({ ...rep, goal: { type: 'distance', value: 2000 } }, 'metric'), '2 km')
  assert.equal(stepGoal({ ...rep, goal: { type: 'time', value: 90 } }, 'metric'), '1:30')
  assert.equal(stepGoal({ ...rep, goal: { type: 'open', value: null } }, 'metric'), null)
  assert.equal(stepDistance(803, 'metric', 2), '803 m')
  assert.equal(stepDistance(2004.6, 'metric', 2), '2.00 km')
})

test('a target is shown where the figure it is about is', () => {
  assert.equal(paceTarget(target, 'metric'), '4:55–5:10')
  assert.equal(paceTarget(target, 'imperial'), '7:55–8:19')
  assert.equal(heartRateTarget(target), null)
  const beats = { ...target, type: 'heartRate', min: 150, max: 165, pace_fast: null, pace_slow: null }
  assert.equal(heartRateTarget(beats), '150–165')
  assert.equal(paceTarget(beats, 'metric'), null)
  assert.equal(heartRateTarget({ ...beats, type: 'heartRateZone', min: null, max: null, zone: 2 }), 'Zone 2')
})

test('a step’s result', () => {
  assert.deepEqual(stepResult(rep), { text: 'On target', tone: 'good' })
  assert.deepEqual(stepResult({ ...rep, in_target: false, off_target: 'slower' }), { text: 'Slower', tone: 'off' })
  assert.equal(stepResult({ ...rep, state: 'not_run', in_target: null })?.text, 'Not run')
  assert.equal(stepResult({ ...rep, state: 'short', in_target: null })?.text, 'Cut short')
  assert.equal(stepResult({ ...rep, in_target: null }), null)
  assert.equal(stepResult(recorded), null)
})

test('a plain run has no steps worth a card', () => {
  assert.equal(hasStepsToShow(undefined), false)
  assert.equal(hasStepsToShow(data([], 'no_steps_recorded')), false)
  assert.equal(hasStepsToShow(data([recorded], 'no_session')), false)
  assert.equal(hasStepsToShow(data([{ ...rep, target: null, in_target: null }])), false)
  assert.equal(hasStepsToShow(data([rep])), true)
  assert.equal(hasStepsToShow(data([recorded, recorded], 'steps_differ')), true)
  assert.notEqual(unmatchedNote('session_changed'), null)
  assert.equal(unmatchedNote('no_session'), null)
})
