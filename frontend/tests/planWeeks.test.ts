/*
 * lib/planWeeks.ts: which week and phase a plan is in. In New York, where a
 * plan's start date read as midnight UTC is the evening before, and where the
 * clocks change on 8 March and 1 November 2026.
 */
import assert from 'node:assert/strict'
import { afterEach, mock, test } from 'node:test'
import {
  currentPhaseIndex,
  goalWeek,
  phaseWeekRange,
  phaseWeeks,
  planFraction,
  planTotalWeeks,
  planWeek,
  weekOffset,
} from '../src/lib/planWeeks'

process.env.TZ = 'America/New_York'

afterEach(() => mock.timers.reset())

// Eight weeks from a Monday, in phases of three, one, three and one week.
const plan = { status: 'active', start_date: '2026-11-23', end_date: '2027-01-17' }
const phases = [
  { name: 'Build', weeks: [1, 2, 3] },
  { name: 'Absorb', weeks: [4] },
  { name: 'Peak', weeks: [5, 6, 7] },
  { name: 'Taper', weeks: [8] },
]

test('the phase is the one that names the week', () => {
  // Divided evenly, each phase would get two weeks: Absorb from 7 December.
  assert.equal(currentPhaseIndex(plan, phases, '2026-11-23'), 0)
  assert.equal(currentPhaseIndex(plan, phases, '2026-12-13'), 0)
  assert.equal(currentPhaseIndex(plan, phases, '2026-12-14'), 1)
  assert.equal(currentPhaseIndex(plan, phases, '2026-12-21'), 2)
  assert.equal(currentPhaseIndex(plan, phases, '2027-01-10'), 2)
  assert.equal(currentPhaseIndex(plan, phases, '2027-01-11'), 3)
  assert.equal(currentPhaseIndex(plan, phases, '2027-01-17'), 3)
})

test('weeks begin on the weekday the plan starts', () => {
  const thursday = { status: 'active', start_date: '2026-12-10', end_date: '2026-12-30' }
  const two = [{ weeks: [1] }, { weeks: [2, 3] }]
  assert.equal(currentPhaseIndex(thursday, two, '2026-12-16'), 0)
  assert.equal(currentPhaseIndex(thursday, two, '2026-12-17'), 1)
})

test('a plan with a week 0 counts from 0', () => {
  const fromZero = [{ weeks: [0] }, { weeks: [1, 2] }, { weeks: [3] }]
  assert.equal(weekOffset(fromZero), 1)
  assert.equal(weekOffset(phases), 0)
  assert.equal(currentPhaseIndex(plan, fromZero, '2026-11-29'), 0)
  assert.equal(currentPhaseIndex(plan, fromZero, '2026-11-30'), 1)
  assert.equal(currentPhaseIndex(plan, fromZero, '2026-12-14'), 2)
  // Shown counted from 1, as the week of the plan is.
  assert.deepEqual(
    fromZero.map((phase) => phaseWeekRange(phase, 1)),
    ['1', '2–3', '4'],
  )
  assert.equal(goalWeek(3, 1), '4')
})

test('no phase is current outside the plan, or in a week none of them names', () => {
  assert.equal(currentPhaseIndex(plan, phases, '2026-11-22'), -1)
  assert.equal(currentPhaseIndex(plan, phases, '2027-01-18'), -1)
  assert.equal(currentPhaseIndex({ ...plan, status: 'completed' }, phases, '2026-12-21'), -1)
  assert.equal(currentPhaseIndex(plan, [], '2026-12-21'), -1)
  const gap = [{ weeks: [1, 2] }, { weeks: [4, 5] }]
  assert.equal(currentPhaseIndex(plan, gap, '2026-12-08'), -1)
})

test('an open-ended plan has a phase when its phases name their weeks', () => {
  const open = { ...plan, end_date: null }
  assert.equal(currentPhaseIndex(open, phases, '2026-12-21'), 2)
  assert.equal(currentPhaseIndex(open, [{ name: 'Base' }, { name: 'Build' }], '2026-12-21'), -1)
})

test('phases without weeks share the days of the plan evenly', () => {
  const bare = [{ name: 'One' }, { name: 'Two' }, { name: 'Three' }, { name: 'Four' }]
  assert.equal(currentPhaseIndex(plan, bare, '2026-12-06'), 0)
  assert.equal(currentPhaseIndex(plan, bare, '2026-12-07'), 1)
  assert.equal(currentPhaseIndex(plan, bare, '2027-01-17'), 3)
})

test('a phase may write its weeks as a list, a number or a range', () => {
  assert.deepEqual(phaseWeeks({ weeks: [1, 2] }), [1, 2])
  assert.deepEqual(phaseWeeks({ weeks: 4 }), [4])
  assert.deepEqual(phaseWeeks({ weeks: '4' }), [4])
  assert.deepEqual(phaseWeeks({ weeks: '1-3' }), [1, 2, 3])
  assert.deepEqual(phaseWeeks({ weeks: '5 – 6' }), [5, 6])
  for (const weeks of ['first month', '6-2', '1-99999999', 2.5]) assert.deepEqual(phaseWeeks({ weeks }), [])
  assert.deepEqual(phaseWeeks({}), [])
})

test('the weeks of a phase read as ranges', () => {
  assert.equal(phaseWeekRange({ weeks: [1, 2, 3] }, 0), '1–3')
  assert.equal(phaseWeekRange({ weeks: [4] }, 0), '4')
  assert.equal(phaseWeekRange({ weeks: [6, 1, 3, 4, 3] }, 0), '1, 3–4, 6')
  assert.equal(phaseWeekRange({ name: 'Base' }, 0), null)
})

test('a goal week that is not a number stays as written', () => {
  assert.equal(goalWeek(6, 0), '6')
  assert.equal(goalWeek('6', 1), '7')
  assert.equal(goalWeek('race week', 1), 'race week')
})

test('the first and last day belong to the first and last week', () => {
  assert.equal(planTotalWeeks(plan), 8)
  assert.equal(planWeek(plan, '2026-11-23'), 1)
  assert.equal(planWeek(plan, '2026-11-29'), 1)
  assert.equal(planWeek(plan, '2026-11-30'), 2)
  assert.equal(planWeek(plan, '2027-01-17'), 8)
  // Three days into a third week.
  assert.equal(planTotalWeeks({ start_date: '2026-12-01', end_date: '2026-12-17' }), 3)
  assert.equal(planTotalWeeks({ ...plan, end_date: null }), null)
  // Over the change of the clocks.
  assert.equal(planWeek({ start_date: '2026-10-26', end_date: null }, '2026-11-02'), 2)
})

test('the evening before a week is still the week before', () => {
  // Half past nine on Sunday evening in New York, Monday in UTC.
  mock.timers.enable({ apis: ['Date'], now: new Date('2026-12-14T02:30:00Z') })
  assert.equal(planWeek(plan), 3)
  assert.equal(currentPhaseIndex(plan, phases), 0)
})

test('the last day is not over yet', () => {
  assert.equal(planFraction(plan, '2026-11-23'), 0)
  assert.equal(planFraction(plan, '2026-12-21'), 0.5)
  assert.equal(planFraction(plan, '2027-01-17'), 55 / 56)
  assert.equal(planFraction(plan, '2027-01-18'), 1)
  assert.equal(planFraction(plan, '2026-11-01'), 0)
  assert.equal(planFraction({ ...plan, end_date: null }, '2026-12-21'), null)
})
