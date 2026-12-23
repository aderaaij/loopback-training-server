/**
 * A finished plan looked back on: what was done in its weeks, what became of
 * its goals and what the coach wrote about it. How the figures are worked out
 * is in backend/app/plan_summary.py; the phone app shows the same ones.
 *
 * A figure that ended lower than it began is not coloured as a loss: a block
 * that ends in a taper ends low on purpose.
 */
import { Star } from '@phosphor-icons/react'
import { useState } from 'react'
import {
  distanceUnit,
  distanceValue,
  fmtDay,
  fmtDayYear,
  fmtDistance,
  fmtDurationLong,
  fmtNumber,
} from '../lib/format'
import { t, tn } from '../lib/language'
import { fmtReading, fmtTotalDistance, goalMeasured, goalState, goalTitle } from '../lib/planSummary'
import { usePlanSummary, useRemovePlanReview } from '../lib/queries'
import type { GoalOutcome, Plan, PlanSetback, PlanSummary as Summary, PlanSummaryWeek } from '../lib/types'
import { type Units, useUnits } from '../lib/units'
import { ChartTooltip, GridLines, TipRow, useChartHover } from './charts'
import { CoachTextCard } from './CoachTextCard'
import { ConfirmDialog, ErrorNote, Loading, SectionLabel } from './ui'

const OUTCOME_COLOR: Record<GoalOutcome, string> = {
  met: 'var(--green)',
  partly: 'var(--amber)',
  missed: 'var(--text-3)',
}

function outcomeLabel(outcome: GoalOutcome): string {
  if (outcome === 'met') return t('Met', undefined, 'goal')
  if (outcome === 'partly') return t('Partly met', undefined, 'goal')
  return t('Missed', undefined, 'goal')
}

function Tiles({ summary, units }: { summary: Summary; units: Units }) {
  const { totals, sessions } = summary
  const tiles: [string, string][] = []
  if (totals.distance > 0) tiles.push([t('Distance'), fmtTotalDistance(totals.distance, units)])
  tiles.push([t('Workouts'), String(totals.workouts)], [t('Time'), fmtDurationLong(totals.duration)])
  if (sessions.runs_total > 0) {
    tiles.push([t('Sessions done'), `${sessions.runs_completed}/${sessions.runs_total}`])
    if (totals.extra_workouts > 0) tiles.push([t('Extra workouts'), String(totals.extra_workouts)])
  }
  return (
    <div className="ps-tiles">
      {tiles.map(([label, value]) => (
        <div key={label}>
          <div className="mono-label">{label}</div>
          <div className="ps-value">{value}</div>
        </div>
      ))}
    </div>
  )
}

/** One bar per week: its distance, or its time in a plan that has none (strength). */
function WeekBars({ weeks, units }: { weeks: PlanSummaryWeek[]; units: Units }) {
  const hover = useChartHover(weeks.length)
  const hovered = hover.index != null ? weeks[hover.index] : null
  const byDistance = weeks.some((w) => w.distance > 0)
  const value = (w: PlanSummaryWeek) => (byDistance ? w.distance : w.duration)
  const max = Math.max(0, ...weeks.map(value))
  if (max === 0) return null

  const W = 720
  const H = 130
  const step = W / weeks.length
  // A plan of one or two weeks would otherwise be drawn as a wall.
  const width = Math.min(step * 0.6, 70)
  const labelEvery = Math.ceil(weeks.length / 12)

  return (
    <div className="ps-section">
      <div className="mono-label">
        {byDistance ? t('Distance per week · {unit}', { unit: distanceUnit(units) }) : t('Time per week')}
      </div>
      <div className="chart-hover" {...hover.bind} style={{ marginTop: 10 }}>
        <svg
          width="100%"
          height={H}
          viewBox={`0 0 ${W} ${H}`}
          preserveAspectRatio="none"
          role="img"
          aria-label={weeks
            .map((w) => `${t('Week {n}', { n: w.week })}: ${byDistance ? fmtDistance(w.distance, units, 1) : fmtDurationLong(w.duration)}`)
            .join(', ')}
        >
          <GridLines w={W} h={H} />
          {weeks.map((w, i) => {
            const h = (value(w) / max) * (H - 6)
            const dim = hover.index != null && hover.index !== i
            return (
              <rect
                key={w.week}
                x={i * step + (step - width) / 2}
                y={H - h}
                width={width}
                height={h}
                rx={2}
                fill={value(w) === max ? 'var(--accent)' : 'var(--bar-quiet)'}
                opacity={dim ? 0.4 : 1}
              />
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={weeks.length}>
          {hovered && (
            <>
              <span className="tip-date">
                {t('Week {n}', { n: hovered.week })} · {fmtDay(hovered.start_date)} – {fmtDay(hovered.end_date)}
              </span>
              {byDistance && <TipRow label={t('Distance')} value={fmtDistance(hovered.distance, units, 1)} />}
              <TipRow label={t('Time')} value={fmtDurationLong(hovered.duration)} />
              <TipRow label={t('Workouts')} value={hovered.workouts} />
              {hovered.longest_distance != null && hovered.longest_distance > 0 && (
                <TipRow label={t('Longest workout')} value={fmtDistance(hovered.longest_distance, units, 1)} />
              )}
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="load-axis ps-axis" aria-hidden="true">
        {weeks.map((w, i) => (
          <span key={w.week}>{i % labelEvery === 0 ? w.week : ''}</span>
        ))}
      </div>
    </div>
  )
}

function Progress({ summary, units }: { summary: Summary; units: Units }) {
  const { weekly_distance, longest_run, vo2_max, resting_heart_rate } = summary
  const km = (meters: number) => fmtNumber(distanceValue(meters, units), 1)
  const rows: { label: string; unit: string; first: string; best: string | null; last: string }[] = []
  for (const [label, change] of [
    [t('Distance in a week'), weekly_distance],
    [t('Longest workout'), longest_run],
  ] as const) {
    if (change && change.best.value > 0) {
      rows.push({
        label,
        unit: distanceUnit(units),
        first: km(change.first.value),
        best: km(change.best.value),
        last: km(change.last.value),
      })
    }
  }
  // One reading is not a change.
  if (vo2_max && vo2_max.readings > 1) {
    rows.push({
      label: t('VO2 max'),
      unit: '',
      first: fmtReading(vo2_max.first.value),
      best: fmtReading(vo2_max.highest.value),
      last: fmtReading(vo2_max.last.value),
    })
  }
  if (resting_heart_rate) {
    rows.push({
      label: t('Resting HR'),
      unit: 'bpm',
      first: fmtNumber(resting_heart_rate.first.value),
      best: null,
      last: fmtNumber(resting_heart_rate.last.value),
    })
  }
  if (rows.length === 0) return null

  return (
    <div className="ps-section">
      <table className="ps-progress">
        <thead>
          <tr className="mono-label">
            <th scope="col">{t('Progress')}</th>
            <th scope="col">{t('Start', undefined, 'progress')}</th>
            <th scope="col">{t('Best', undefined, 'progress')}</th>
            <th scope="col">{t('End', undefined, 'progress')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row">
                {row.label}
                {row.unit && <span className="mono-meta"> {row.unit}</span>}
              </th>
              <td>{row.first}</td>
              <td>{row.best ?? '—'}</td>
              <td>{row.last}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="load-note">
        {t('Start is the first week with a workout and end the last full week. VO2 max is the first and last reading, resting heart rate the average of the first and last seven days.')}
      </p>
    </div>
  )
}

function setbackLine(s: PlanSetback): string {
  const kind = s.kind === 'injury' ? t('Injury') : s.kind === 'illness' ? t('Illness') : s.kind
  const until = s.end_date ? fmtDay(s.end_date) : t('still going on')
  return [kind, s.body_part, `${fmtDay(s.start_date)} – ${until}`].filter(Boolean).join(' · ')
}

function Goals({ summary, units }: { summary: Summary; units: Units }) {
  return (
    <div className="ps-section">
      <div className="mono-label">{t('What became of the goals')}</div>
      {summary.goals.map((goal) => {
        const state = goalState(goal)
        const details = [goalMeasured(goal, units), goal.outcome?.note].filter(Boolean)
        return (
          <div className="ps-goal" key={goal.position}>
            <div style={{ minWidth: 0 }}>
              <div>{goalTitle(goal, units)}</div>
              {details.length > 0 && <div className="ps-goal-note">{details.join(' · ')}</div>}
            </div>
            {state && (
              <span
                className="status-pill"
                style={{
                  color: `color-mix(in srgb, ${OUTCOME_COLOR[state]} var(--tint-ink), var(--text))`,
                  background: `color-mix(in srgb, ${OUTCOME_COLOR[state]} 14%, transparent)`,
                }}
              >
                {outcomeLabel(state)}
              </span>
            )}
          </div>
        )
      })}
    </div>
  )
}

function WrapUp({ completion }: { completion: NonNullable<Summary['completion']> }) {
  const { rating, feedback } = completion
  if (!rating && !feedback) return null
  return (
    <div className="ps-section">
      <div className="mono-label">{t('Your wrap-up')}</div>
      {rating != null && (
        <div className="ps-stars" role="img" aria-label={tn('{n} star out of 5', '{n} stars out of 5', rating)}>
          {[1, 2, 3, 4, 5].map((n) => (
            <Star key={n} size={16} weight={n <= rating ? 'fill' : 'regular'} color={n <= rating ? 'var(--gold)' : 'var(--faint)'} />
          ))}
        </div>
      )}
      {feedback && <div className="ps-feedback">{feedback}</div>}
    </div>
  )
}

export function PlanSummary({ plan }: { plan: Plan }) {
  const units = useUnits()
  const { data: summary, error } = usePlanSummary(plan.id)
  const removeReview = useRemovePlanReview()
  const [confirmRemove, setConfirmRemove] = useState(false)

  if (!summary) {
    return (
      <div className="phases-card">
        <SectionLabel>{t('How it went')}</SectionLabel>
        {error ? (
          <div style={{ marginTop: 14 }}>
            <ErrorNote error={error} />
          </div>
        ) : (
          <Loading />
        )}
      </div>
    )
  }

  const { totals, review, completion } = summary
  const stoppedEarly = plan.end_date != null && summary.end_date < plan.end_date

  return (
    <>
      <div className="phases-card">
        <div className="ps-head">
          <SectionLabel>{t('How it went')}</SectionLabel>
          {summary.weeks.length > 0 && (
            <span className="mono-meta">
              {fmtDay(summary.start_date)} – {fmtDayYear(summary.end_date)} · {tn('{n} week', '{n} weeks', summary.weeks.length)}
            </span>
          )}
        </div>
        {stoppedEarly && (
          <p className="load-note" style={{ marginTop: 0, marginBottom: 14 }}>
            {t('Stopped early: it was planned to run until {date}.', { date: fmtDayYear(plan.end_date) })}
          </p>
        )}
        {totals.workouts > 0 ? (
          <>
            <Tiles summary={summary} units={units} />
            <WeekBars weeks={summary.weeks} units={units} />
          </>
        ) : (
          <p className="load-note" style={{ marginTop: 0 }}>
            {t('No workouts were recorded in the days of this plan.')}
          </p>
        )}
        <Progress summary={summary} units={units} />
        {summary.goals.length > 0 && <Goals summary={summary} units={units} />}
        {summary.setbacks.length > 0 && (
          <div className="ps-section">
            <div className="mono-label">{t('Setbacks')}</div>
            {summary.setbacks.map((s) => (
              <div className="ps-goal" key={s.kind + s.start_date + s.body_part}>
                {setbackLine(s)}
              </div>
            ))}
          </div>
        )}
        {completion && <WrapUp completion={completion} />}
        {!review && totals.workouts > 0 && (
          <p className="load-note ps-section">
            {t('Your coach has not written a review of this plan. Ask them to look back on it with you and save one.')}
          </p>
        )}
      </div>

      {review && (
        <CoachTextCard
          label={t('Coach’s review')}
          text={review}
          onRemove={() => {
            removeReview.reset()
            setConfirmRemove(true)
          }}
        />
      )}

      {confirmRemove && (
        <ConfirmDialog
          title={t('Remove this review?')}
          body={
            <>
              {t(
                'This takes your coach’s review off this plan, here and in the phone app, with what it says about the goals. The plan itself stays as it is, and your coach can write a new one.',
              )}
              {removeReview.error && (
                <div style={{ marginTop: 12 }}>
                  <ErrorNote error={removeReview.error} />
                </div>
              )}
            </>
          }
          confirmLabel={t('Remove')}
          busy={removeReview.isPending}
          onCancel={() => setConfirmRemove(false)}
          onConfirm={() => removeReview.mutate(plan.id, { onSuccess: () => setConfirmRemove(false) })}
        />
      )}
    </>
  )
}
