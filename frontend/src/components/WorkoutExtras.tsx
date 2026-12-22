import type { ReactNode } from 'react'
import { fmtDistance, fmtNumber } from '../lib/format'
import { t } from '../lib/language'
import { useShoes, useWorkoutFuel } from '../lib/queries'
import type { WorkoutRead } from '../lib/types'
import type { Units } from '../lib/units'
import { fuelFigures, fuelPlace } from '../lib/workoutExtras'
import '../styles/workoutExtras.css'
import { SectionLabel } from './ui'

function Row({ label, sub, value }: { label: string; sub?: string | null; value: ReactNode }) {
  return (
    <div className="wx-row">
      <span className="wx-label">
        {label}
        {sub && <span className="wx-sub">{sub}</span>}
      </span>
      <span className="wx-value">{value}</span>
    </div>
  )
}

/**
 * What else is stored about a workout: heart rate after the end, its VO2 max,
 * the pair of shoes and what was taken. Read-only, and only what is there.
 *
 * The heart rates are the readings themselves, without a drop or a word on
 * how good they are: how the athlete stopped decides most of it.
 */
export function WorkoutExtras({ workout, units }: { workout: WorkoutRead; units: Units }) {
  const { data: shoes } = useShoes(workout.shoe_id != null)
  const { data: fuel } = useWorkoutFuel(workout.id)

  const shoe = shoes?.find((s) => s.id === workout.shoe_id)
  const entries = fuel?.entries ?? []
  const total = fuel && entries.length > 1 ? fuelFigures(fuel.summary) : ''
  const afterwards = [
    { label: t('At the end'), bpm: workout.end_heart_rate },
    { label: t('After 1 minute'), bpm: workout.heart_rate_after_1min },
    { label: t('After 2 minutes'), bpm: workout.heart_rate_after_2min },
  ].filter((r) => r.bpm != null)
  const vo2 = workout.vo2_max

  const body = afterwards.length > 0 || vo2 != null
  const gear = shoe != null || entries.length > 0
  if (!body && !gear) return null

  return (
    <div className={body && gear ? 'det-grid-half' : 'wx-single'}>
      {body && (
        <div className="chart-card wx-card">
          {afterwards.length > 0 && (
            <>
              <SectionLabel>{t('Heart rate after the workout')}</SectionLabel>
              {afterwards.map((r) => (
                <Row key={r.label} label={r.label} value={`${Math.round(r.bpm!)} bpm`} />
              ))}
            </>
          )}
          {vo2 != null && (
            <>
              <SectionLabel>{t('VO2 max')}</SectionLabel>
              <Row label={t('Apple Health’s estimate for this workout')} value={`${fmtNumber(vo2, 1)} mL/kg/min`} />
            </>
          )}
        </div>
      )}
      {gear && (
        <div className="chart-card wx-card">
          {shoe && (
            <>
              <SectionLabel>{t('Shoes')}</SectionLabel>
              <Row label={shoe.name} value={t('{distance} in total', { distance: fmtDistance(shoe.distance, units, 0) })} />
            </>
          )}
          {entries.length > 0 && (
            <>
              <SectionLabel>{t('Taken during the workout')}</SectionLabel>
              {entries.map((e) => (
                <Row key={e.id} label={e.name} sub={fuelPlace(e, units)} value={fuelFigures(e) || '—'} />
              ))}
              {total && <Row label={t('Total')} value={total} />}
            </>
          )}
        </div>
      )}
    </div>
  )
}
