import { distanceUnit, distanceValue, fmtNumber, fmtNumberUpTo } from './format'
import { t } from './language'
import type { FuelEntry } from './types'
import type { Units } from './units'

type Figures = Pick<FuelEntry, 'volumeMl' | 'carbsG' | 'caffeineMg'>

/** What an entry or a total holds: "500 ml · 40 g carbs · 100 mg caffeine".
 *  A figure that is missing or zero is left out: nothing was logged for it. */
export function fuelFigures(f: Figures): string {
  return [
    f.volumeMl ? `${fmtNumber(f.volumeMl)} ml` : null,
    f.carbsG ? t('{n} g carbs', { n: fmtNumberUpTo(f.carbsG, 1) }) : null,
    f.caffeineMg ? t('{n} mg caffeine', { n: fmtNumber(f.caffeineMg) }) : null,
  ]
    .filter(Boolean)
    .join(' · ')
}

/** Where in the run it was taken: "at 5 km". Null when that was not logged. */
export function fuelPlace(entry: FuelEntry, units: Units): string | null {
  if (entry.atDistance == null) return null
  const distance = `${fmtNumberUpTo(distanceValue(entry.atDistance, units), 1)} ${distanceUnit(units)}`
  return t('at {distance}', { distance })
}
