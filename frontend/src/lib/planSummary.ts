import { convertGoalTarget, fmtDistance, fmtNumber, fmtNumberUpTo } from './format'
import { t, tn } from './language'
import type { GoalOutcome, PlanSummaryGoal } from './types'
import type { Units } from './units'

/** The statuses that say a plan is over, whatever its dates (the server's `CLOSED`). */
const CLOSED = new Set(['completed', 'archived', 'abandoned'])

export const isPlanClosed = (status: string) => CLOSED.has(status)

/**
 * What became of a goal, by the phone app's rule. What the workouts say comes
 * first: a target that was reached is met, whatever the coach wrote. Otherwise
 * the coach's verdict, which can call a near miss partly met. Null when
 * neither says anything.
 */
export function goalState(goal: PlanSummaryGoal): GoalOutcome | null {
  if (goal.measured?.met) return 'met'
  return goal.outcome?.outcome ?? (goal.measured ? 'missed' : null)
}

/** A figure in the goal's own unit, in the athlete's: "28 km", "17.4 mi", "4". */
function goalFigure(goal: PlanSummaryGoal, value: number, units: Units): string {
  if (goal.type === 'frequency') return tn('{n} workout', '{n} workouts', value)
  if (!goal.unit) return fmtNumberUpTo(value)
  const converted = convertGoalTarget(value, goal.unit, units)
  return `${fmtNumberUpTo(converted.target)} ${converted.unit}`
}

/** "Distance in a week: 28 km" for a goal that is measured, else as the coach worded it. */
export function goalTitle(goal: PlanSummaryGoal, units: Units): string {
  const target =
    typeof goal.target === 'number'
      ? goalFigure(goal, goal.target, units)
      : goal.target && [goal.target, goal.unit].filter(Boolean).join(' ')
  const known: Record<string, string> = {
    weekly_volume: t('Distance in a week'),
    long_run: t('Longest workout'),
    frequency: t('Workouts in a week'),
  }
  const type = goal.type.replace(/_/g, ' ')
  const name = known[goal.type] ?? (goal.description || type.charAt(0).toUpperCase() + type.slice(1))
  return target ? `${name}: ${target}` : name
}

/**
 * What was measured for a goal. The week is not said to be the week of the
 * best figure: for a goal that was met it is the first week that reached the
 * target, and a later one can have gone further.
 */
export function goalMeasured(goal: PlanSummaryGoal, units: Units): string | null {
  if (!goal.measured) return null
  const { actual, met, week } = goal.measured
  const best = goalFigure(goal, actual, units)
  return met
    ? t('Reached in week {week} · best {best}', { week, best })
    : t('Best {best}, in week {week}', { week, best })
}

/** Meters as a total: "151 km", "82.4 km". */
export function fmtTotalDistance(meters: number, units: Units): string {
  const digits = meters >= 100_000 ? 0 : 1
  return fmtDistance(meters, units, digits)
}

/** Whole numbers stay whole: "44.4", "45". */
export const fmtReading = (value: number) => fmtNumber(value, Number.isInteger(value) ? 0 : 1)
