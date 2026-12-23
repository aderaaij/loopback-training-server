import { fmtNumber } from './format'
import type { Units } from './units'

const M_PER_FT = 0.3048

const METRES: Record<string, number> = {
  mm: 0.001,
  cm: 0.01,
  m: 1,
  km: 1000,
  in: 0.0254,
  ft: M_PER_FT,
  yd: 0.9144,
  mi: 1609.344,
}

/**
 * The metres the watch says were climbed, from the text Health's metadata
 * comes in ("12460 cm", "124.6 m"). Null when there is none or it cannot be
 * read. The route's altitudes are no stand-in: they waver, and what they add
 * up to is not the climb. The server reads the same text for the coach
 * (backend/app/elevation.py).
 */
export function watchClimb(metadata: unknown): number | null {
  const raw = (metadata as Record<string, unknown> | null | undefined)?.HKElevationAscended
  if (typeof raw !== 'string') return null
  const found = /^(\d+(?:\.\d+)?(?:e[+-]?\d+)?) ([a-z]+)$/i.exec(raw)
  if (!found || !Object.hasOwn(METRES, found[2])) return null
  const metres = Number(found[1]) * METRES[found[2]]
  return Number.isFinite(metres) ? metres : null
}

export const climbUnit = (units: Units) => (units === 'imperial' ? 'ft' : 'm')

/** A climb as a whole number of metres or feet, without the unit. */
export function fmtClimb(metres: number, units: Units): string {
  return fmtNumber(units === 'imperial' ? metres / M_PER_FT : metres)
}
