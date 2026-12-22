import { distanceUnit, distanceValue, fmtDuration, fmtNumber, fmtNumberUpTo, fmtPace } from './format'
import { t } from './language'
import type { WorkoutStep, WorkoutSteps, WorkoutStepTarget } from './types'
import type { Units } from './units'

/**
 * The words of the interval results card (components/StepResults.tsx). What a
 * step was and whether it was inside its target is the server's to say
 * (backend/app/step_results.py); nothing here judges.
 */

/** "Rep 3 of 6", "Warm-up"; for a step nobody can name, its place in the run. */
export function stepName(step: WorkoutStep, position: number): string {
  switch (step.role) {
    case 'warmup':
      return t('Warm-up')
    case 'cooldown':
      return t('Cooldown')
    case 'recovery':
      return t('Rest')
    case 'work':
      return step.repeats != null && step.repeats > 1
        ? t('Rep {n} of {total}', { n: step.repeat ?? 0, total: step.repeats })
        : t('Work')
    default:
      return t('Step {n}', { n: position })
  }
}

/** A step's distance: "803 m" under a kilometre, "2.01 km", "0.5 mi". */
export function stepDistance(meters: number | null, units: Units, digits?: number): string {
  if (meters == null) return '—'
  if (units === 'metric' && meters < 1000) return `${fmtNumber(meters)} m`
  const value = distanceValue(meters, units)
  return `${digits == null ? fmtNumberUpTo(value, 2) : fmtNumber(value, digits)} ${distanceUnit(units)}`
}

/** What the step asked for: "800 m", "1:30". Null for an open step. */
export function stepGoal(step: WorkoutStep, units: Units): string | null {
  const goal = step.goal
  if (goal?.value == null) return null
  if (goal.type === 'distance') return stepDistance(goal.value, units)
  if (goal.type === 'time') return fmtDuration(goal.value)
  return `${fmtNumber(goal.value)} kcal`
}

/** The pace a step was to be run at, fast end first: "4:55–5:10". */
export function paceTarget(target: WorkoutStepTarget | null, units: Units): string | null {
  if (target?.type !== 'speed' || target.pace_fast == null || target.pace_slow == null) return null
  return `${fmtPace(target.pace_fast, units)}–${fmtPace(target.pace_slow, units)}`
}

/** The heart rate a step was to be run at: "150–165", "Zone 2". */
export function heartRateTarget(target: WorkoutStepTarget | null): string | null {
  if (target?.type === 'heartRateZone' && target.zone != null) return t('Zone {n}', { n: target.zone })
  if (target?.type !== 'heartRate' || target.min == null || target.max == null) return null
  return `${Math.round(target.min)}–${Math.round(target.max)}`
}

/** How a step came out, in a word or two; null when there is nothing to say. */
export function stepResult(step: WorkoutStep): { text: string; tone: 'good' | 'off' | 'quiet' } | null {
  if (step.state === 'not_run') return { text: t('Not run'), tone: 'quiet' }
  if (step.in_target) return { text: t('On target'), tone: 'good' }
  switch (step.off_target) {
    case 'faster':
      return { text: t('Faster'), tone: 'off' }
    case 'slower':
      return { text: t('Slower'), tone: 'off' }
    case 'lower':
      return { text: t('Heart rate lower'), tone: 'off' }
    case 'higher':
      return { text: t('Heart rate higher'), tone: 'off' }
  }
  return step.state === 'short' ? { text: t('Cut short'), tone: 'quiet' } : null
}

/**
 * Whether there is something to show: a session of more than one step, or a
 * single one with a verdict. Without a match, the watch's own records when
 * there are several; a plain run is one record and says nothing new.
 */
export function hasStepsToShow(data: WorkoutSteps | undefined): data is WorkoutSteps {
  if (!data) return false
  return data.steps.length > 1 || data.steps.some((s) => s.in_target != null)
}

/** Why the steps stand without their plan. Null when there was none to join. */
export function unmatchedNote(reason: string | null): string | null {
  switch (reason) {
    case 'session_changed':
      return t('The planned session was changed after this run, so the steps are shown as the watch recorded them.')
    case 'session_gone':
      return t('The planned session is no longer there, so the steps are shown as the watch recorded them.')
    case 'steps_differ':
    case 'no_planned_steps':
      return t('These steps do not fit the planned session, so they are shown as the watch recorded them.')
    default:
      return null
  }
}
