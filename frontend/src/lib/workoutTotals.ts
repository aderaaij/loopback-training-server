import type { WorkoutSplit, WorkoutSummaryRow } from './types'

/**
 * The rows of the month `today` is in, from a summary per month. Not those of
 * the newest month there is: before the first workout of a month that is an
 * earlier one, and its totals would stand under "This month".
 */
export function monthRows(rows: WorkoutSummaryRow[], today: string): WorkoutSummaryRow[] {
  return rows.filter((row) => row.period.slice(0, 7) === today.slice(0, 7))
}

/** A split's pace in seconds per km; null for one without the figures for it. */
export function splitPace(split: WorkoutSplit): number | null {
  if (split.pace != null) return split.pace
  if (split.duration == null || !split.distance) return null
  return split.duration / (split.distance / 1000)
}

/** The rest of a kilometre a run ends on. */
export const isPartialSplit = (split: WorkoutSplit) => split.distance != null && split.distance < 950

/** Average pace over splits, each by its distance: the last one is usually a short piece. */
export function averageSplitPace(splits: WorkoutSplit[]): number | null {
  let seconds = 0
  let km = 0
  for (const split of splits) {
    const pace = splitPace(split)
    if (pace == null) continue
    const length = (split.distance ?? 1000) / 1000
    seconds += pace * length
    km += length
  }
  return km > 0 ? seconds / km : null
}

/** The fastest kilometre. A few metres at the end are not one, unless there is nothing else. */
export function fastestSplitPace(splits: WorkoutSplit[]): number | null {
  const full = splits.filter((split) => !isPartialSplit(split))
  const paces = (full.length > 0 ? full : splits).map(splitPace).filter((pace) => pace != null)
  return paces.length > 0 ? Math.min(...paces) : null
}
