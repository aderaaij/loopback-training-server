import { todayKey } from './format'
import type { Plan, PlanPhase } from './types'

/**
 * Where a plan is: its week, its phase, how far along. The coach numbers the
 * weeks of a plan's phases and goals, and the server passes the numbers on
 * unread, so the rule for reading them is here and has to stay the phone
 * app's (`TrainingPlanMetadata.zeroBased`): week 1 is the seven days that
 * begin on the start date, except in a plan with a week 0 in its phases,
 * which counts from 0. Everything is shown counted from 1.
 */

type Dated = Pick<Plan, 'start_date' | 'end_date'>

const DAY_MS = 86_400_000

/** A longer range than any plan is a typo, not a list of weeks. */
const MAX_WEEK = 520

/**
 * A calendar day as a day count. Through UTC, where every day has 24 hours:
 * the days between two dates come out whole wherever the dashboard is open.
 */
function dayNumber(day: string): number {
  return Date.parse(`${day.slice(0, 10)}T00:00:00Z`) / DAY_MS
}

/** Whole weeks from `start` to `day`, or null when either is not a date. */
function weeksBetween(start: string, day: string): number | null {
  const weeks = Math.floor((dayNumber(day) - dayNumber(start)) / 7)
  return Number.isFinite(weeks) ? weeks : null
}

/** How many weeks a plan has, a last one of a few days included; null when it is open-ended. */
export function planTotalWeeks(plan: Dated): number | null {
  if (!plan.end_date) return null
  const weeks = weeksBetween(plan.start_date, plan.end_date)
  return weeks == null || weeks < 0 ? null : weeks + 1
}

/** The plan's week `today` falls in, from 1; 0 or less before it starts. */
export function planWeek(plan: Dated, today = todayKey()): number | null {
  const weeks = weeksBetween(plan.start_date, today)
  return weeks == null ? null : weeks + 1
}

/** The part of the plan's days that are over, 0 to 1. Its last day is not over yet. */
export function planFraction(plan: Dated, today = todayKey()): number | null {
  if (!plan.end_date) return null
  const days = dayNumber(plan.end_date) - dayNumber(plan.start_date) + 1
  if (!(days > 0)) return null
  return Math.min(1, Math.max(0, (dayNumber(today) - dayNumber(plan.start_date)) / days))
}

function wholeNumber(value: unknown): number | null {
  if (typeof value === 'number') return Number.isInteger(value) ? value : null
  return typeof value === 'string' && /^\s*\d+\s*$/.test(value) ? Number(value) : null
}

/**
 * The week numbers of a phase as the coach wrote them. The coach is asked for
 * a list, but the metadata is free-form and holds a single number or "1-3"
 * too. Empty for anything else.
 */
export function phaseWeeks(phase: PlanPhase): number[] {
  const weeks: unknown = phase?.weeks
  if (Array.isArray(weeks)) return weeks.map(wholeNumber).filter((week) => week != null)
  const single = wholeNumber(weeks)
  if (single != null) return [single]
  const range = typeof weeks === 'string' ? weeks.match(/^\s*(\d+)\s*[-–—]\s*(\d+)\s*$/) : null
  if (!range) return []
  const [first, last] = [Number(range[1]), Number(range[2])]
  if (last < first || last > MAX_WEEK) return []
  return Array.from({ length: last - first + 1 }, (_, i) => first + i)
}

/** What to add to the plan's own week numbers to count them from 1. */
export function weekOffset(phases: PlanPhase[]): 0 | 1 {
  return phases.some((phase) => phaseWeeks(phase).some((week) => week < 1)) ? 1 : 0
}

/** "1–3", "4", "1, 3–4", counted from 1; null for a phase without week numbers. */
export function phaseWeekRange(phase: PlanPhase, offset: number): string | null {
  const weeks = [...new Set(phaseWeeks(phase))].sort((a, b) => a - b).map((week) => week + offset)
  if (weeks.length === 0) return null
  const runs: [number, number][] = []
  for (const week of weeks) {
    const run = runs.at(-1)
    if (run && week === run[1] + 1) run[1] = week
    else runs.push([week, week])
  }
  return runs.map(([first, last]) => (first === last ? `${first}` : `${first}–${last}`)).join(', ')
}

/** A goal's `by_week`, counted from 1; one that is not a number stays as written. */
export function goalWeek(byWeek: unknown, offset: number): string {
  const week = wholeNumber(byWeek)
  return week == null ? String(byWeek) : String(week + offset)
}

/**
 * Index of the phase the plan is in, or -1: for a plan that is not running, and
 * for a week no phase names. Only a plan whose phases name no weeks at all has
 * its days divided evenly over them, which is a guess.
 */
export function currentPhaseIndex(
  plan: Dated & Pick<Plan, 'status'>,
  phases: PlanPhase[],
  today = todayKey(),
): number {
  if (plan.status !== 'active' || phases.length === 0) return -1
  if (today < plan.start_date || (plan.end_date && today > plan.end_date)) return -1

  const numbered = phases.map(phaseWeeks)
  if (numbered.some((weeks) => weeks.length > 0)) {
    const week = planWeek(plan, today)
    if (week == null) return -1
    return numbered.findIndex((weeks) => weeks.includes(week - weekOffset(phases)))
  }

  const fraction = planFraction(plan, today)
  return fraction == null ? -1 : Math.min(phases.length - 1, Math.floor(fraction * phases.length))
}
