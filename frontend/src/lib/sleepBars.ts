import type { HealthMetricsDay } from './types'

/** One drawn bar of the sleep chart: a night, or a week of nights averaged. */
export type SleepBar = {
  key: string
  label: string
  nights: number
  /** How many of those nights have a breakdown. The stages are averaged over these. */
  stagedNights: number
  duration: number | null
  deep: number
  core: number
  rem: number
  /** Asleep with no stage recorded; everything, when no night has a breakdown. */
  unspecified: number
}

const mean = (values: number[]): number | null =>
  values.length ? values.reduce((a, b) => a + b, 0) / values.length : null

/** Whether any stage of sleep was recorded: `awake` and `unspecified` say nothing about one. */
function isStaged({ sleep_stages: s }: HealthMetricsDay): boolean {
  return s != null && (s.deep ?? 0) + (s.core ?? 0) + (s.rem ?? 0) > 0
}

export function sleepBar(rows: HealthMetricsDay[], key: string, label: string): SleepBar {
  const staged = rows.filter(isStaged)
  // Divided by the number of STAGED nights, not all nights: a night with no
  // breakdown contributes nothing to a stage, and dividing by it would drag
  // every stage down.
  const stage = (k: 'deep' | 'core' | 'rem' | 'unspecified') => mean(staged.map((d) => d.sleep_stages?.[k] ?? 0)) ?? 0
  const duration = mean(rows.filter((d) => d.sleep_duration != null).map((d) => d.sleep_duration!))
  return {
    key,
    label,
    nights: rows.filter((d) => d.sleep_duration != null || d.sleep_stages != null).length,
    stagedNights: staged.length,
    duration,
    deep: stage('deep'),
    core: stage('core'),
    rem: stage('rem'),
    unspecified: staged.length > 0 ? stage('unspecified') : (duration ?? 0),
  }
}
