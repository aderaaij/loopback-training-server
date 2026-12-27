import type { CalendarEntry } from './types'

export type EntryStatus = 'completed' | 'skipped' | 'missed' | 'optional' | 'upcoming'

/**
 * Where a calendar entry stands, for its status mark.
 *
 * `today` is a local YYYY-MM-DD key from `todayKey()`, the same one the
 * calendar's "today" highlight uses, so date keys compare as strings.
 * Missed means strictly before today: a session scheduled today is never
 * missed. Strength entries carry no queue status, so they can only be
 * completed, missed or upcoming. `completed` already reflects a run's
 * queue status (the endpoint sets it from `status === "completed"`).
 *
 * A run the athlete may leave out is never missed: before today and not done
 * it is `optional`, which says it was left out. Ahead of its day it is
 * upcoming like any other, and the screens name it optional beside that.
 */
export function entryStatus(
  entry: Pick<CalendarEntry, 'date' | 'status' | 'completed'> & Partial<Pick<CalendarEntry, 'optional'>>,
  today: string,
): EntryStatus {
  if (entry.completed) return 'completed'
  if (entry.status === 'skipped') return 'skipped'
  if (entry.date < today) return entry.optional ? 'optional' : 'missed'
  return 'upcoming'
}
