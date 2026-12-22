import { fmtDuration, fmtPace, paceUnit } from '../lib/format'
import { t } from '../lib/language'
import type { WorkoutSteps } from '../lib/types'
import type { Units } from '../lib/units'
import { heartRateTarget, paceTarget, stepDistance, stepGoal, stepName, stepResult, unmatchedNote } from '../lib/workoutSteps'
import '../styles/steps.css'
import { SectionLabel } from './ui'

/**
 * A structured session step by step: what was asked in small under what was
 * run. Each step is held against its own target and nothing is said about the
 * run as a whole; that is the planned session card's, from the phone.
 */
export function StepResults({ data, units }: { data: WorkoutSteps; units: Units }) {
  const note = data.matched ? null : unmatchedNote(data.reason)
  const judged = data.steps.some((s) => s.in_target != null)
  return (
    <div className="chart-card st-card">
      <div className="chart-head">
        <SectionLabel>{t('Step by step')}</SectionLabel>
      </div>
      <div className="st-table" role="table">
        <div className="st-row st-head" role="row">
          <span role="columnheader">{t('Step')}</span>
          <span role="columnheader">{t('Duration')}</span>
          <span role="columnheader">{t('Pace')}</span>
          <span role="columnheader">{t('Avg HR')}</span>
          <span role="columnheader" />
        </div>
        {data.steps.map((step, i) => {
          const result = stepResult(step)
          const ran = step.state !== 'not_run'
          return (
            <div className={`st-row${step.role === 'work' ? ' st-work' : ''}`} role="row" key={i}>
              <span role="cell">
                <span className="st-name">{stepName(step, i + 1)}</span>
                <span className="st-sub">{stepGoal(step, units)}</span>
              </span>
              <span role="cell">
                <span className="st-value">{ran ? fmtDuration(step.duration) : '—'}</span>
                <span className="st-sub">{ran && step.distance != null && stepDistance(step.distance, units, 2)}</span>
              </span>
              <span role="cell">
                <span className="st-value">
                  {step.pace != null ? fmtPace(step.pace, units) : '—'}
                  {step.pace != null && <span className="st-unit"> {paceUnit(units)}</span>}
                </span>
                <span className="st-sub">{paceTarget(step.target, units)}</span>
              </span>
              <span role="cell">
                <span className="st-value">{step.average_heart_rate ?? '—'}</span>
                <span className="st-sub">{heartRateTarget(step.target)}</span>
              </span>
              <span role="cell" className={result ? `st-result st-${result.tone}` : undefined}>
                {result?.text}
              </span>
            </div>
          )
        })}
      </div>
      {(note || judged) && (
        <div className="st-foot">
          {note ??
            t(
              'Under each step and its pace is what was planned. Pace over a short rep comes from GPS and can be several seconds off, so look at the reps together.',
            )}
        </div>
      )}
    </div>
  )
}
