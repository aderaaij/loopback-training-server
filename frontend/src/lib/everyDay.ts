/**
 * One entry per calendar day for a chart that places its rows by position.
 *
 * The API sends a row only for a day that has something on it. Drawn as they
 * come, a week without the watch closes up: the days around it stand side by
 * side and the line runs on as if nothing was missing.
 */

const DAY_MS = 86_400_000
/** Longer than any range the charts offer. A stray date years off is not filled up to. */
const MAX_STEPS = 800

/**
 * The rows, oldest first, with a blank one for each day between the first and
 * the last that has none: its date under `key`, everything else null. With
 * `step` 7 the rows are weeks. In UTC, where every day is as long as the next.
 */
export function everyDay<T, K extends keyof T>(rows: T[], key: K, step = 1): T[] {
  if (rows.length === 0) return rows
  const time = (row: T) => Date.parse(String(row[key]))
  const first = time(rows[0])
  const slots = Math.round((time(rows[rows.length - 1]) - first) / (step * DAY_MS)) + 1
  if (!(slots > rows.length && slots <= MAX_STEPS)) return rows
  const byDay = new Map(rows.map((row) => [String(row[key]), row]))
  const nothing = Object.fromEntries(Object.keys(rows[0] as object).map((field) => [field, null]))
  return Array.from({ length: slots }, (_, i) => {
    const day = new Date(first + i * step * DAY_MS).toISOString().slice(0, 10)
    return byDay.get(day) ?? ({ ...nothing, [key]: day } as T)
  })
}
