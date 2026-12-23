import { Heartbeat } from '@phosphor-icons/react'
import { useMemo, useState } from 'react'
import { usePageHeader } from '../components/PageHeader'
import {
  ChartTooltip,
  Crosshair,
  GridLines,
  TipRow,
  areaFromLine,
  groupByWeek,
  linePath,
  nearestReading,
  useChartHover,
  yFor,
} from '../components/charts'
import { NutritionSection } from '../components/NutritionCards'
import { SleepTimesChart } from '../components/SleepTimesChart'
import { NightlyCharts, UsualArea, UsualExplained, UsualLine } from '../components/UsualCharts'
import { EmptyState, ErrorNote, Loading, SectionLabel } from '../components/ui'
import { everyDay } from '../lib/everyDay'
import { addDays, fmtDay, fmtHoursMinutes, fmtNumber, fmtWeight, toDateKey } from '../lib/format'
import { t, tn } from '../lib/language'
import { useHealthMetrics, useMetricsUsual, useNutrition, useNutritionSummary } from '../lib/queries'
import { useUnits } from '../lib/units'
import { chartDomain, inHalf, usualBand } from '../lib/usualRange'
import type { HealthMetricsDay, MetricsUsual } from '../lib/types'
import '../styles/workouts.css'
import '../styles/health.css'

// `weekly` is what the range toggle actually does to the daily bar charts:
// beyond ~5 weeks a day-per-bar chart is a 3px slot nobody can read or hover,
// so those ranges aggregate into ISO weeks. The line charts keep every day —
// a dense line is still a legible line.
const RANGES = [
  { key: '30', days: 30, weekly: false },
  { key: '90', days: 90, weekly: true },
  { key: '365', days: 365, weekly: true },
] as const

type Range = (typeof RANGES)[number]

function rangeLabel(key: Range['key']): string {
  switch (key) {
    case '30':
      return t('30d')
    case '90':
      return t('90d')
    case '365':
      return t('1y')
  }
}

const SLEEP_COLORS = { deep: 'var(--sleep-deep)', core: 'var(--sleep-core)', rem: 'var(--sleep-rem)' }

const mean = (values: number[]): number | null =>
  values.length ? values.reduce((a, b) => a + b, 0) / values.length : null

function RecoveryChart({ days, usual }: { days: HealthMetricsDay[]; usual?: MetricsUsual }) {
  const W = 1080
  const H = 180
  const rhr = days.map((d) => d.resting_heart_rate)
  const hrv = days.map((d) => d.hrv_sdnn)
  const rhrBand = usualBand(days, usual, 'resting_heart_rate')
  const hrvBand = usualBand(days, usual, 'hrv_sdnn')
  const rhrDomain = chartDomain(rhr, rhrBand)
  const hrvDomain = chartDomain(hrv, hrvBand)
  const apart = rhrBand != null && hrvBand != null
  const rhrLine = linePath(rhr, { w: W, h: H, connectGaps: true, ...(apart ? inHalf(rhrDomain, 'lower') : rhrDomain) })
  const hrvLine = linePath(hrv, { w: W, h: H, connectGaps: true, ...(apart ? inHalf(hrvDomain, 'upper') : hrvDomain) })

  const lastOf = (vals: (number | null)[]) => {
    for (let i = vals.length - 1; i >= 0; i--) if (vals[i] != null) return vals[i]
    return null
  }
  const lastRhr = lastOf(rhr)
  const lastHrv = lastOf(hrv)
  // Hooks before the early return: a chart that vanishes when its data does
  // must not change the hook count on the way out.
  const hover = useChartHover(days.length, 'point')
  const hovered = hover.index != null ? days[hover.index] : null
  if (!rhrLine.path && !hrvLine.path) return null
  const px = (i: number) => (days.length > 1 ? (i * W) / (days.length - 1) : W / 2)

  return (
    <div className="chart-card" style={{ gridColumn: 'span 2' }}>
      <div className="chart-head">
        <SectionLabel>{t('Recovery · resting HR + HRV')}</SectionLabel>
        <div className="hm-legend">
          {lastRhr != null && (
            <span style={{ color: 'var(--orange)' }}>
              <span className="line-swatch" style={{ background: 'var(--orange)' }} />
              {t('RHR {n} bpm', { n: Math.round(lastRhr) })}
            </span>
          )}
          {lastHrv != null && (
            <span style={{ color: 'var(--green)' }}>
              <span className="line-swatch" style={{ background: 'var(--green)' }} />
              {t('HRV {n} ms', { n: Math.round(lastHrv) })}
            </span>
          )}
        </div>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
          <UsualArea band={hrvBand} line={hrvLine} w={W} h={H} count={days.length} color="var(--green)" />
          <UsualArea band={rhrBand} line={rhrLine} w={W} h={H} count={days.length} color="var(--orange)" />
          <GridLines w={W} h={H} rows={3} />
          {hover.index != null && <Crosshair x={px(hover.index)} h={H} />}
          {hrvLine.path && (
            <path d={hrvLine.path} fill="none" stroke="var(--green)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          )}
          {rhrLine.path && (
            <path d={rhrLine.path} fill="none" stroke="var(--orange)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          )}
          {/* Markers only on the hovered sample — a dot on all 365 would be a
              solid band, and the line already carries the shape. */}
          {hovered?.hrv_sdnn != null && (
            <circle cx={px(hover.index!)} cy={yFor(hovered.hrv_sdnn, hrvLine, H)} r={4}
              fill="var(--green)" stroke="var(--card-deep)" strokeWidth="2" />
          )}
          {hovered?.resting_heart_rate != null && (
            <circle cx={px(hover.index!)} cy={yFor(hovered.resting_heart_rate, rhrLine, H)} r={4}
              fill="var(--orange)" stroke="var(--card-deep)" strokeWidth="2" />
          )}
        </svg>
        <ChartTooltip index={hover.index} count={days.length} mode="point">
          {hovered && (
            <>
              <span className="tip-date">{fmtDay(hovered.date)}</span>
              <TipRow color="var(--orange)" label={t('Resting HR')}
                value={hovered.resting_heart_rate != null ? `${Math.round(hovered.resting_heart_rate)} bpm` : '—'} />
              <TipRow color="var(--green)" label={t('HRV')}
                value={hovered.hrv_sdnn != null ? `${Math.round(hovered.hrv_sdnn)} ms` : '—'} />
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="usual-lines">
        <UsualLine metric={usual?.metrics.resting_heart_rate} label={t('Resting HR')} color="var(--orange)" unit="bpm" />
        <UsualLine metric={usual?.metrics.hrv_sdnn} label={t('HRV')} color="var(--green)" unit="ms" />
      </div>
    </div>
  )
}

/** Index of the day nearest `from` that carries a weight, searching outwards. */
function nearestWeighIn(days: HealthMetricsDay[], from: number): number | null {
  for (let r = 0; r < days.length; r++) {
    if (from - r >= 0 && days[from - r].weight != null) return from - r
    if (from + r < days.length && days[from + r].weight != null) return from + r
  }
  return null
}

/** One drawn bar: a night, or a week of nights averaged. */
type SleepBar = {
  key: string
  label: string
  nights: number
  duration: number | null
  deep: number
  core: number
  rem: number
  staged: boolean
}

function sleepBars(days: HealthMetricsDay[], weekly: boolean): SleepBar[] {
  const toBar = (rows: HealthMetricsDay[], key: string, label: string): SleepBar => {
    const staged = rows.filter((d) => d.sleep_stages != null)
    const stage = (k: 'deep' | 'core' | 'rem') =>
      // Divided by the number of STAGED nights, not all nights: a night with
      // no breakdown contributes nothing to a stage, and dividing by it would
      // drag every stage down and make the stack fall short of the total.
      mean(staged.map((d) => d.sleep_stages?.[k] ?? 0)) ?? 0
    return {
      key,
      label,
      nights: rows.filter((d) => d.sleep_duration != null || d.sleep_stages != null).length,
      duration: mean(rows.filter((d) => d.sleep_duration != null).map((d) => d.sleep_duration!)),
      deep: stage('deep'),
      core: stage('core'),
      rem: stage('rem'),
      staged: staged.length > 0,
    }
  }
  if (!weekly) return days.map((d) => toBar([d], d.date, fmtDay(d.date)))
  return groupByWeek(days, (d) => d.date).map((g) =>
    toBar(g.rows, g.week, t('week of {date}', { date: fmtDay(g.week) })),
  )
}

function SleepChart({ days, range }: { days: HealthMetricsDay[]; range: Range }) {
  const bars = sleepBars(days, range.weekly)
  // Before the early return — the hook count must not depend on the data.
  const hover = useChartHover(bars.length)
  const hovered = hover.index != null ? bars[hover.index] : null
  if (bars.every((b) => b.nights === 0)) return null
  const W = 480
  const H = 150
  const bw = W / Math.max(bars.length, 1)
  const maxSecs = Math.max(...bars.map((b) => Math.max(b.duration ?? 0, b.deep + b.core + b.rem)), 1)
  // Over the whole selected range, not the drawn window — they are the same
  // set now, which is the point: the toggle used to move the data and leave
  // this number pinned to the last 14 nights.
  const avg = mean(days.filter((d) => d.sleep_duration != null).map((d) => d.sleep_duration!))

  return (
    <div className="chart-card" style={{ background: 'var(--card)' }}>
      <div className="chart-head">
        <SectionLabel>{range.weekly ? t('Sleep · weekly') : t('Sleep')}</SectionLabel>
        <span className="mono-meta">{avg != null ? t('{value} avg', { value: fmtHoursMinutes(avg) }) : '—'}</span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
          {bars.map((b, i) => {
            const scale = (v: number) => (v / maxSecs) * (H - 10)
            const deep = scale(b.deep)
            const core = scale(b.core)
            const rem = scale(b.rem)
            const total = deep + core + rem
            const x = i * bw + bw * 0.16
            const width = bw * 0.68
            const op = hover.index != null && hover.index !== i ? 0.4 : 1
            if (total === 0 && b.duration != null) {
              // no stage breakdown — single block
              const h = scale(b.duration)
              return <rect key={b.key} x={x} y={H - h} width={width} height={h} rx={2} fill={SLEEP_COLORS.core} opacity={0.65 * op} />
            }
            const top = H - total
            return (
              <g key={b.key} opacity={op}>
                <rect x={x} y={top} width={width} height={deep} rx={2} fill={SLEEP_COLORS.deep} />
                <rect x={x} y={top + deep} width={width} height={core} fill={SLEEP_COLORS.core} />
                <rect x={x} y={top + deep + core} width={width} height={rem} rx={2} fill={SLEEP_COLORS.rem} />
              </g>
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={bars.length}>
          {hovered && (
            <>
              <span className="tip-date">{hovered.label}</span>
              {hovered.nights > 0 && (
                <TipRow label={range.weekly ? t('Asleep · avg') : t('Asleep')}
                  value={hovered.duration != null ? fmtHoursMinutes(hovered.duration) : '—'} />
              )}
              {hovered.staged ? (
                <>
                  <TipRow color={SLEEP_COLORS.deep} label={t('Deep')} value={fmtHoursMinutes(hovered.deep)} />
                  <TipRow color={SLEEP_COLORS.core} label={t('Core')} value={fmtHoursMinutes(hovered.core)} />
                  <TipRow color={SLEEP_COLORS.rem} label={t('REM')} value={fmtHoursMinutes(hovered.rem)} />
                </>
              ) : hovered.nights === 0 ? (
                <span className="tip-note">{t('Nothing recorded.')}</span>
              ) : (
                <span className="tip-note">{t('No stage breakdown recorded.')}</span>
              )}
              {range.weekly && hovered.nights > 0 && (
                <span className="tip-note">
                  {tn('{n} night recorded', '{n} nights recorded', hovered.nights)}
                </span>
              )}
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="chart-legend">
        <span className="cl">
          <span className="sw" style={{ background: SLEEP_COLORS.deep }} />
          {t('Deep')}
        </span>
        <span className="cl">
          <span className="sw" style={{ background: SLEEP_COLORS.core }} />
          {t('Core')}
        </span>
        <span className="cl">
          <span className="sw" style={{ background: SLEEP_COLORS.rem }} />
          {t('REM')}
        </span>
      </div>
    </div>
  )
}

function WeightChart({ days }: { days: HealthMetricsDay[] }) {
  const units = useUnits()
  // The line is auto-scaled with no axis labels, so it plots kg as sent; only
  // the readouts convert.
  const values = days.map((d) => d.weight)
  const present = values.filter((v): v is number => v != null)
  // Hover resolves in the FULL day series — that is the axis the line is drawn
  // on — and then snaps to the nearest day that actually holds a reading.
  // Indexing the weigh-ins directly would space them evenly, which they are
  // not, and the marker would drift off the line it is meant to sit on.
  const hover = useChartHover(days.length, 'point')
  const at = hover.index != null ? nearestWeighIn(days, hover.index) : null
  const hovered = at != null ? days[at] : null
  if (present.length < 2) return null
  const W = 480
  const H = 150
  const line = linePath(values, { w: W, h: H, pad: 0.25, connectGaps: true })
  const last = present[present.length - 1]
  const px = (i: number) => (days.length > 1 ? (i * W) / (days.length - 1) : W / 2)

  return (
    <div className="chart-card">
      <div className="chart-head">
        <SectionLabel>{t('Weight')}</SectionLabel>
        <span className="mono-meta">{fmtWeight(last, units)}</span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
          <GridLines w={W} h={H} rows={2} />
          <path d={areaFromLine(line.path, W, H)} fill="color-mix(in srgb, var(--accent) 10%, transparent)" />
          <path d={line.path} fill="none" stroke="var(--accent)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          {hovered && at != null && (
            <>
              <Crosshair x={px(at)} h={H} />
              <circle cx={px(at)} cy={yFor(hovered.weight!, line, H)} r={4}
                fill="var(--accent)" stroke="var(--card-deep)" strokeWidth="2" />
            </>
          )}
        </svg>
        <ChartTooltip index={at} count={days.length} mode="point">
          {hovered && (
            <>
              <span className="tip-date">{fmtDay(hovered.date)}</span>
              <TipRow color="var(--accent)" label={t('Weight')} value={fmtWeight(hovered.weight, units)} />
              {hovered.body_fat_percentage != null && (
                <TipRow label={t('Body fat')} value={`${fmtNumber(hovered.body_fat_percentage, 1)} %`} />
              )}
              {hovered.lean_body_mass != null && (
                <TipRow label={t('Lean mass')} value={fmtWeight(hovered.lean_body_mass, units)} />
              )}
            </>
          )}
        </ChartTooltip>
      </div>
    </div>
  )
}

function Vo2Chart({ days }: { days: HealthMetricsDay[] }) {
  // Apple records VO2 max only on some outdoor runs, so most days are empty.
  // The line bridges them (connectGaps) instead of dropping to zero, and hover
  // snaps to the nearest real reading in full-day index space, like Weight.
  const values = days.map((d) => d.vo2_max)
  const present = values.filter((v): v is number => v != null)
  const hover = useChartHover(days.length, 'point')
  const at = hover.index != null ? nearestReading(days, hover.index, (d) => d.vo2_max != null) : null
  const hovered = at != null ? days[at] : null
  if (present.length < 2) return null
  const W = 480
  const H = 150
  const line = linePath(values, { w: W, h: H, pad: 0.25, connectGaps: true })
  const last = present[present.length - 1]
  // Round first, then take the sign: -0.04 must not print "−0.0".
  const change = Math.round((last - present[0]) * 10) / 10
  const changeText = change === 0 ? fmtNumber(0, 1) : `${change > 0 ? '+' : '−'}${fmtNumber(Math.abs(change), 1)}`
  const px = (i: number) => (days.length > 1 ? (i * W) / (days.length - 1) : W / 2)

  return (
    <div className="chart-card">
      <div className="chart-head">
        <SectionLabel>{t('VO2 max')}</SectionLabel>
        <span className="mono-meta">
          {fmtNumber(last, 1)} · {changeText}
        </span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
          <GridLines w={W} h={H} rows={2} />
          <path d={areaFromLine(line.path, W, H)} fill="color-mix(in srgb, var(--green) 10%, transparent)" />
          <path d={line.path} fill="none" stroke="var(--green)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          {hovered && at != null && (
            <>
              <Crosshair x={px(at)} h={H} />
              <circle cx={px(at)} cy={yFor(hovered.vo2_max!, line, H)} r={4}
                fill="var(--green)" stroke="var(--card-deep)" strokeWidth="2" />
            </>
          )}
        </svg>
        <ChartTooltip index={at} count={days.length} mode="point">
          {hovered && (
            <>
              <span className="tip-date">{fmtDay(hovered.date)}</span>
              <TipRow color="var(--green)" label={t('VO2 max')} value={`${fmtNumber(hovered.vo2_max!, 1)} ml/kg/min`} />
            </>
          )}
        </ChartTooltip>
      </div>
    </div>
  )
}

type StepBar = { key: string; label: string; days: number; steps: number | null; active: number | null }

function stepBars(days: HealthMetricsDay[], weekly: boolean): StepBar[] {
  const toBar = (all: HealthMetricsDay[], key: string, label: string): StepBar => {
    const rows = all.filter((d) => d.steps != null)
    return {
      key,
      label,
      days: rows.length,
      steps: mean(rows.map((d) => d.steps!)),
      active: mean(
        rows.filter((d) => d.active_energy_burned != null).map((d) => d.active_energy_burned!),
      ),
    }
  }
  if (!weekly) return days.map((d) => toBar([d], d.date, fmtDay(d.date)))
  return groupByWeek(days, (d) => d.date).map((g) =>
    toBar(g.rows, g.week, t('week of {date}', { date: fmtDay(g.week) })),
  )
}

function StepsChart({ days, range }: { days: HealthMetricsDay[]; range: Range }) {
  const bars = stepBars(days, range.weekly)
  // Before the early return — the hook count must not depend on the data.
  const hover = useChartHover(bars.length)
  const hovered = hover.index != null ? bars[hover.index] : null
  if (bars.every((b) => b.steps == null)) return null
  const W = 1080
  const H = 120
  const bw = W / bars.length
  const max = Math.max(...bars.map((b) => b.steps ?? 0), 10000)
  // Over every day in range. A weekly bar is already a mean, so averaging the
  // bars would weight a 3-day week the same as a 7-day one.
  const avg = mean(days.filter((d) => d.steps != null).map((d) => d.steps!))

  return (
    <div className="chart-card" style={{ gridColumn: 'span 2', background: 'var(--card)' }}>
      <div className="chart-head">
        <SectionLabel>{range.weekly ? t('Steps · weekly average') : t('Daily steps')}</SectionLabel>
        <span className="mono-meta">{avg != null ? t('{value} avg', { value: fmtNumber(Math.round(avg), 0, true) }) : '—'}</span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
          {bars.map((b, i) => {
            if (b.steps == null) return null
            const h = Math.max(2, (b.steps / max) * (H - 10))
            return (
              <rect
                key={b.key}
                x={i * bw + bw * 0.12}
                y={H - h}
                width={bw * 0.76}
                height={h}
                rx={3}
                opacity={hover.index != null && hover.index !== i ? 0.4 : 1}
                fill={b.steps > 10000 ? 'var(--green)' : 'var(--bar-quieter)'}
              />
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={bars.length}>
          {hovered && (
            <>
              <span className="tip-date">{hovered.label}</span>
              {hovered.steps != null ? (
                <TipRow color={hovered.steps > 10000 ? 'var(--green)' : 'var(--accent)'}
                  label={range.weekly ? t('Steps · avg/day') : t('Steps')}
                  value={fmtNumber(Math.round(hovered.steps), 0, true)} />
              ) : (
                <span className="tip-note">{t('Nothing recorded.')}</span>
              )}
              {hovered.active != null && (
                <TipRow label={range.weekly ? t('Active · avg/day') : t('Active energy')}
                  value={`${Math.round(hovered.active)} kcal`} />
              )}
              {range.weekly && hovered.days > 0 && (
                <span className="tip-note">
                  {tn('{n} day recorded', '{n} days recorded', hovered.days)}
                </span>
              )}
            </>
          )}
        </ChartTooltip>
      </div>
    </div>
  )
}

export function Health() {
  const [range, setRange] = useState<Range>(RANGES[0])
  const start = toDateKey(addDays(new Date(), -range.days))
  const { data, isLoading, error } = useHealthMetrics(start)
  const usual = useMetricsUsual().data
  const nutrition = useNutrition(start)
  const nutritionSummary = useNutritionSummary(start, 'week')

  // API returns desc by date, and nothing for a day without a reading; the
  // charts want chronological order and a place for every day.
  const days = useMemo(() => everyDay([...(data ?? [])].reverse(), 'date'), [data])
  const nutritionDays = useMemo(() => [...(nutrition.data ?? [])].reverse(), [nutrition.data])

  usePageHeader(
    t('Health trends'),
    data ? tn('{n} day of metrics in range', '{n} days of metrics in range', data.length) : undefined,
  )

  return (
    <div className="screen">
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 18 }}>
        <div className="seg-toggle">
          {RANGES.map((r) => (
            <button key={r.key} className={range.key === r.key ? 'on' : ''} aria-pressed={range.key === r.key} onClick={() => setRange(r)}>
              {rangeLabel(r.key)}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorNote error={error} />}
      {isLoading && <Loading label={t('Loading metrics…')} />}

      {!isLoading && days.length === 0 && !error && (
        <div className="card">
          <EmptyState icon={Heartbeat} title={t('No health data in this range')}>
            {t(
              'Daily metrics (sleep, resting HR, HRV, weight, steps) sync from HealthKit via the iOS app. Widen the range or check the app is logged in.',
            )}
          </EmptyState>
        </div>
      )}

      {days.length > 0 && (
        <div className="health-grid">
          <RecoveryChart days={days} usual={usual} />
          <SleepChart days={days} range={range} />
          <WeightChart days={days} />
          <SleepTimesChart start={start} weekly={range.weekly} />
          <StepsChart days={days} range={range} />
          <Vo2Chart days={days} />
          <NightlyCharts days={days} usual={usual} />
          <UsualExplained usual={usual} />
        </div>
      )}

      {nutrition.error && <ErrorNote error={nutrition.error} />}
      {/* With nothing at all in range the metrics empty state above says it
          once; no need for a second card saying it again. */}
      {!nutrition.isLoading && !nutrition.error && (days.length > 0 || nutritionDays.length > 0) && (
        <NutritionSection
          days={nutritionDays}
          periods={nutritionSummary.data?.periods ?? []}
          // Same range, same fetch as the charts above — the energy balance is
          // a join of these two series on the day, done here rather than
          // server-side because both are already in hand.
          metrics={days}
        />
      )}
    </div>
  )
}
