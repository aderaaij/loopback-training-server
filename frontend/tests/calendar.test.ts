/*
 * What a calendar entry's status mark says (lib/calendarStatus.ts) and where
 * a click on it goes (lib/calendarLink.ts).
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { entryLink } from '../src/lib/calendarLink.ts'
import { entryStatus } from '../src/lib/calendarStatus.ts'

const TODAY = '2026-12-10'

// A run carries its queue status; a strength session carries none.
const run = (date: string, status: string | null, completed = false) => ({ date, status, completed })
// One the athlete may leave out.
const extra = (date: string, status: string | null, completed = false) => ({ ...run(date, status, completed), optional: true })
const strength = (date: string, completed = false) => ({ date, status: null, completed })

test('a session in the past that was not done is missed', () => {
  assert.equal(entryStatus(run('2026-12-09', 'pending'), TODAY), 'missed')
  assert.equal(entryStatus(run('2026-12-09', 'fetched'), TODAY), 'missed')
  assert.equal(entryStatus(strength('2026-11-30'), TODAY), 'missed')
})

test("today's session is never missed", () => {
  assert.equal(entryStatus(run(TODAY, 'pending'), TODAY), 'upcoming')
  assert.equal(entryStatus(strength(TODAY), TODAY), 'upcoming')
})

test('a session ahead is upcoming', () => {
  assert.equal(entryStatus(run('2026-12-11', 'pending'), TODAY), 'upcoming')
  assert.equal(entryStatus(strength('2027-01-04'), TODAY), 'upcoming')
})

test('a completed session is completed, whenever it was', () => {
  assert.equal(entryStatus(run('2026-12-01', 'completed', true), TODAY), 'completed')
  assert.equal(entryStatus(run(TODAY, 'completed', true), TODAY), 'completed')
  assert.equal(entryStatus(strength('2026-12-01', true), TODAY), 'completed')
  // Done ahead of its day.
  assert.equal(entryStatus(run('2026-12-12', 'completed', true), TODAY), 'completed')
})

test('a skipped run is skipped, not missed', () => {
  assert.equal(entryStatus(run('2026-12-01', 'skipped'), TODAY), 'skipped')
  assert.equal(entryStatus(run('2026-12-20', 'skipped'), TODAY), 'skipped')
})

test('an optional run that was left out is not missed', () => {
  assert.equal(entryStatus(extra('2026-12-09', 'synced'), TODAY), 'optional')
  assert.equal(entryStatus(extra('2026-12-01', 'pending'), TODAY), 'optional')
  // An ordinary run of the same day is.
  assert.equal(entryStatus({ ...run('2026-12-09', 'synced'), optional: false }, TODAY), 'missed')
})

test('an optional run is like any other until its day has passed, and when it was done or skipped', () => {
  assert.equal(entryStatus(extra(TODAY, 'synced'), TODAY), 'upcoming')
  assert.equal(entryStatus(extra('2026-12-13', 'pending'), TODAY), 'upcoming')
  assert.equal(entryStatus(extra('2026-12-06', 'completed', true), TODAY), 'completed')
  assert.equal(entryStatus(extra('2026-12-06', 'skipped'), TODAY), 'skipped')
})

test('a workout recorded for a skipped run counts', () => {
  assert.equal(entryStatus(run('2026-12-01', 'skipped', true), TODAY), 'completed')
})

test('days compare across a month and a year', () => {
  assert.equal(entryStatus(run('2026-11-30', 'pending'), '2026-12-01'), 'missed')
  assert.equal(entryStatus(run('2026-12-31', 'pending'), '2027-01-01'), 'missed')
  assert.equal(entryStatus(run('2027-01-01', 'pending'), '2026-12-31'), 'upcoming')
  // The ninth is before the tenth, also as text.
  assert.equal(entryStatus(run('2026-12-09', 'pending'), '2026-12-10'), 'missed')
  assert.equal(entryStatus(run('2026-12-10', 'pending'), '2026-12-09'), 'upcoming')
})

// ── where a click goes ──

const entry = (
  kind: 'run' | 'strength',
  ids: { queueId?: string; workoutId?: string; planId?: string } = {},
) => ({ kind, queueId: ids.queueId ?? null, workoutId: ids.workoutId ?? null, planId: ids.planId ?? null })

test('an entry with a recorded workout opens that workout', () => {
  assert.equal(entryLink(entry('run', { workoutId: 'w1', queueId: 'q1', planId: 'p1' })), '/workouts/w1')
  assert.equal(entryLink(entry('strength', { workoutId: 'w2', planId: 'p1' })), '/workouts/w2')
})

test('a run that has not been done opens the queue at its item', () => {
  assert.equal(entryLink(entry('run', { queueId: 'q1' })), '/queue#q1')
  // Not its plan: the queue item is the run.
  assert.equal(entryLink(entry('run', { queueId: 'q1', planId: 'p1' })), '/queue#q1')
})

test('a strength session that has not been done opens its plan', () => {
  assert.equal(entryLink(entry('strength', { planId: 'p1' })), '/plans/p1')
})

test('an entry with nowhere to go has no link', () => {
  assert.equal(entryLink(entry('run')), null)
  assert.equal(entryLink(entry('run', { planId: 'p1' })), null)
  assert.equal(entryLink(entry('strength')), null)
})
