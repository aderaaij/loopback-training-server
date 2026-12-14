/**
 * Training load on the Overview: one bar per week, and one sentence that sets
 * the last 7 days against the athlete's usual week.
 *
 * The figures come from GET /api/workouts/load and how they are worked out is
 * in backend/app/training_load.py. What this card must not do is turn them
 * into a verdict: there is no zone, no threshold and no red or green here,
 * because the ratio behind the sentence is a description of what was done and
 * not a measure of risk. The sentence says "more" or "less" and by how much,
 * and the note under the chart says what the figure is.
 *
 * Colour: the four activities a watch usually scores have a fixed colour each,
 * by activity and never by rank, and everything else folds into a neutral
 * "Other". Four and not one per activity type because any two can end up next
 * to each other in a stack: this set was validated for every pair against
 * --card (lightness band, chroma, worst pair ΔE 8.9 with red-green colour
 * blindness and 20.2 with full colour vision, contrast), and a fifth hue did
 * not pass. They are darker steps of the app's activity colours, which sit
 * above the lightness band for a filled bar on this background.
 */
import { ChartTooltip, GridLines, TipRow, useChartHover } from './charts'
import { ErrorNote, SectionLabel } from './ui'
import { fmtDay, fmtDurationLong, fmtNumber } from '../lib/format'
import { t, tn } from '../lib/language'
import { useTrainingLoad } from '../lib/queries'
import type { LoadComparison, TrainingLoad, WeeklyLoad } from '../lib/types'

const WEEKS = 12

const SERIES = [
  { key: 'running', color: '#e2582c' },
  { key: 'walking', color: '#3f9f6f' },
  { key: 'cycling', color: '#2b6cb8' },
  { key: 'traditionalStrength', color: '#ad80f2' },
]
const OTHER = { key: 'other', color: '#8a8276' }

/** An activity type's name. Spelled out so each one is a text `t()` can find. */
function activityLabel(type: string): string {
  switch (type) {
    case 'running':
      return t('Running')
    case 'walking':
      return t('Walking')
    case 'cycling':
      return t('Cycling')
    case 'traditionalStrength':
      return t('Strength')
    case 'flexibility':
      return t('Flexibility')
    case 'mixedCardio':
      return t('Mixed cardio')
    case 'rowing':
      return t('Rowing')
    case 'elliptical':
      return t('Elliptical')
    case 'snowboarding':
      return t('Snowboarding')
    case 'other':
      return t('Other')
    default:
      return type
  }
}

const whole = (value: number) => fmtNumber(Math.round(value), 0, true)
const duration = (minutes: number) => fmtDurationLong(minutes * 60)

/** A week's load split over the fixed series, the rest as "Other". */
function segments(week: WeeklyLoad): { key: string; color: string; load: number }[] {
  const named = SERIES.map((s) => ({
    ...s,
    load: week.by_activity.find((a) => a.activity_type === s.key)?.load ?? 0,
  }))
  const rest = week.by_activity
    .filter((a) => !SERIES.some((s) => s.key === a.activity_type))
    .reduce((sum, a) => sum + a.load, 0)
  return [...named, { ...OTHER, load: rest }]
}

function comparisonSentence(c: LoadComparison): string {
  if (c.status === 'not_enough_history') {
    return tn(
      'Not enough history yet to compare the last 7 days with a usual week: that takes four weeks, and there is {n} day so far.',
      'Not enough history yet to compare the last 7 days with a usual week: that takes four weeks, and there are {n} days so far.',
      c.history_days,
    )
  }
  if (c.status === 'no_baseline' || c.change_percent == null) {
    return t('The last 7 days cannot be compared with a usual week: no workout in the four weeks before them has an effort score.')
  }
  if (c.change_percent > 0) {
    return t('The last 7 days were about {percent}% more load than your usual week.', { percent: c.change_percent })
  }
  if (c.change_percent < 0) {
    return t('The last 7 days were about {percent}% less load than your usual week.', { percent: -c.change_percent })
  }
  return t('The last 7 days were about the same load as your usual week.')
}

function WeeklyBars({ data }: { data: TrainingLoad }) {
  const weeks = [...data.weekly].reverse() // oldest on the left
  const hover = useChartHover(weeks.length)
  const hovered = hover.index != null ? weeks[hover.index] : null
  if (weeks.length === 0) return null

  const W = 720
  const H = 170
  const GAP = 2 // surface gap between stacked segments
  const bw = W / weeks.length
  const max = Math.max(...weeks.map((w) => w.load), 1)
  const shown = [...SERIES, OTHER].filter((s) =>
    weeks.some((w) => segments(w).some((seg) => seg.key === s.key && seg.load > 0)),
  )

  return (
    <>
      {shown.length > 1 && (
        <div className="hm-legend load-legend">
          {shown.map((s) => (
            <span key={s.key}>
              <span className="load-swatch" style={{ background: s.color }} />
              {activityLabel(s.key)}
            </span>
          ))}
        </div>
      )}
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
          aria-label={t('Training load per week for the last {weeks} weeks', { weeks: weeks.length })}>
          <GridLines w={W} h={H} rows={3} />
          {weeks.map((w, i) => {
            const x = i * bw + bw * 0.2
            const width = bw * 0.6
            const dim = hover.index != null && hover.index !== i
            let y = H
            return (
              // The week still running is drawn lighter: it is not a short week yet.
              <g key={w.week_start} opacity={(w.complete ? 1 : 0.45) * (dim ? 0.4 : 1)}>
                {segments(w).map((seg) => {
                  if (seg.load <= 0) return null
                  const h = (seg.load / max) * (H - 12)
                  y -= h
                  const rect = <rect key={seg.key} x={x} y={y} width={width} height={Math.max(h - GAP, 1)} rx={2} fill={seg.color} />
                  y -= GAP
                  return rect
                })}
              </g>
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={weeks.length}>
          {hovered && (
            <>
              <span className="tip-date">
                {fmtDay(hovered.week_start)} – {fmtDay(hovered.week_end)}
                {!hovered.complete && ` · ${t('in progress')}`}
              </span>
              {segments(hovered)
                .filter((seg) => seg.load > 0)
                .map((seg) => (
                  <TipRow key={seg.key} color={seg.color} label={activityLabel(seg.key)} value={whole(seg.load)} />
                ))}
              <TipRow label={t('Load')} value={whole(hovered.load)} />
              <TipRow label={t('Time')} value={duration(hovered.minutes)} />
              {hovered.unscored_workouts > 0 && (
                <TipRow label={t('No effort score')}
                  value={`${hovered.unscored_workouts} · ${duration(hovered.unscored_minutes)}`} />
              )}
              <TipRow label={t('Days without a workout')} value={hovered.days_without_workout} />
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="load-axis" aria-hidden="true">
        {weeks.map((w, i) => (
          <span key={w.week_start}>
            {!w.complete && i === weeks.length - 1
              ? t('this week')
              : (weeks.length - 1 - i) % 3 === 0
                ? fmtDay(w.week_start)
                : ''}
          </span>
        ))}
      </div>
    </>
  )
}

export function TrainingLoadCard() {
  const { data, error } = useTrainingLoad(WEEKS)
  if (!data) {
    if (!error) return null
    // The request failed. Say so: a card that is simply not there reads as
    // nothing to show.
    return (
      <div className="card load-card">
        <div className="load-head">
          <SectionLabel>{t('Training load · per week')}</SectionLabel>
        </div>
        <ErrorNote error={error} />
      </div>
    )
  }

  const { totals, comparison } = data
  const unscored = totals.by_activity.filter((a) => a.unscored_workouts > 0)
  const { recent, baseline } = comparison

  return (
    <div className="card load-card">
      <div className="load-head">
        <SectionLabel>{t('Training load · per week')}</SectionLabel>
      </div>

      {totals.workouts === 0 && comparison.history_days === 0 ? (
        <p className="load-note">{t('No workouts yet. Once they arrive from the phone, each week’s load shows here.')}</p>
      ) : totals.workouts === 0 ? (
        <p className="load-note">{t('No workouts in the last {weeks} weeks.', { weeks: WEEKS })}</p>
      ) : (
        <>
          <p className="load-sentence">{comparisonSentence(comparison)}</p>
          {comparison.status === 'ok' && baseline && (
            <p className="load-figures">
              {t('{recent} from {from} to {to} · {usual} in an average week of the {days} days before', {
                recent: whole(recent.load),
                from: fmtDay(recent.start_date),
                to: fmtDay(recent.end_date),
                usual: whole(baseline.load_per_week),
                days: baseline.days,
              })}
            </p>
          )}

          {totals.load > 0 ? (
            <WeeklyBars data={data} />
          ) : (
            <p className="load-note">
              {t('None of the workouts in these weeks has an effort score, so there is no load to draw.')}
            </p>
          )}

          {totals.unscored_workouts > 0 && (
            <p className="load-note">
              {tn(
                '{n} workout in these weeks has no effort score and is not in the load ({time}).',
                '{n} workouts in these weeks have no effort score and are not in the load ({time}).',
                totals.unscored_workouts,
                { time: duration(totals.unscored_minutes) },
              )}{' '}
              <span className="load-unscored">
                {unscored.map((a) => `${activityLabel(a.activity_type)} ${a.unscored_workouts}`).join(' · ')}
              </span>
            </p>
          )}
          <p className="load-note">
            {t('Load is a workout’s effort (1 to 10) times its minutes, added up per week. It shows how much you did against what you are used to. It is not a risk score and does not predict injury.')}
          </p>
        </>
      )}
    </div>
  )
}
