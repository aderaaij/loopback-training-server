import type { PlanRace } from './types'

/**
 * A plan's races as the goals card shows them. The server reads them from
 * wherever the coach wrote them (`races` on a plan read, since 0.1.51), so a
 * plan that wrote its race the older way (`goals` as an object,
 * `goals.tune_up_races`) shows its races too. A race goal of the list is not
 * listed again as a goal, where it read as a row of `key: value`; what else
 * it says (a distance, a target time) follows on its race's line.
 */
export interface RaceLine {
  race: PlanRace
  /** The race goal's other keys, as the coach wrote them. */
  details: [string, unknown][]
}

/** What the race line itself already says. */
const RACE_GOAL_KEYS = new Set(['type', 'name', 'race', 'race_date', 'raceDate', 'date', 'priority'])

function isRaceGoal(goal: unknown): goal is Record<string, unknown> {
  return (
    typeof goal === 'object' &&
    goal !== null &&
    !Array.isArray(goal) &&
    (goal as Record<string, unknown>).type === 'race'
  )
}

/** The day a race goal names, by its first ten characters, as the server reads it. */
function goalDay(goal: Record<string, unknown>): string | null {
  for (const key of ['race_date', 'raceDate', 'date']) {
    const value = goal[key]
    if (typeof value === 'string' && value.length >= 10) return value.slice(0, 10)
  }
  return null
}

/**
 * The races, soonest first as the server lists them, each with the details of
 * the race goal of its day, and the goals left to list as goals. A race goal
 * the server could not read (no day) stays a goal, so nothing the coach wrote
 * goes missing.
 */
export function splitRaceGoals(
  goals: unknown[],
  races: PlanRace[] | undefined,
): { races: RaceLine[]; goals: unknown[] } {
  const raceGoals = goals.filter(isRaceGoal)
  const lines = (races ?? []).map((race) => {
    const goal = raceGoals.find((g) => goalDay(g) === race.date)
    return { race, details: goal ? Object.entries(goal).filter(([key]) => !RACE_GOAL_KEYS.has(key)) : [] }
  })
  const shown = new Set(lines.map((line) => line.race.date))
  return {
    races: lines,
    goals: goals.filter((g) => {
      if (!isRaceGoal(g)) return true
      const day = goalDay(g)
      return day === null || !shown.has(day)
    }),
  }
}
