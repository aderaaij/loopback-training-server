/**
 * The athlete's usual range on the Health screen, and the charts of the three
 * metrics the watch measures mostly during sleep: breathing rate, blood oxygen
 * and wrist temperature.
 *
 * Both describe and neither judges. The band is the line's own colour, faint,
 * and a value outside it looks like any other: no marker, no warning colour,
 * no word for it. How the range is worked out is in
 * backend/app/metrics_usual.py, and where it goes on a chart in
 * lib/usualRange.ts.
 */
import { fmtDay, fmtNumber, fmtTemperature, temperatureUnit, temperatureValue } from '../lib/format'
import { t } from '../lib/language'
import type { HealthMetricsDay, MetricUsual, MetricsUsual } from '../lib/types'
import { useUnits } from '../lib/units'
import { type UsualBand, chartDomain, usualBand, usualText } from '../lib/usualRange'
import { ChartTooltip, Crosshair, GridLines, TipRow, linePath, nearestReading, useChartHover, yFor } from './charts'
import { SectionLabel } from './ui'

const NIGHT_COLOR = 'var(--sleep-core)'

/** The usual range behind a line, in viewBox units. */
export function UsualArea({ band, line, w, h, count, color }: {
  band: UsualBand | null
  line: { path: string; min: number; max: number }
  w: number
  h: number
  count: number
  color: string
}) {
  if (!band || !line.path) return null
  const x = count > 1 ? (band.from * w) / (count - 1) : 0
  const top = yFor(band.high, line, h)
  // A usual without any spread is still drawn, as a hairline.
  return <rect x={x} y={top} width={w - x} height={Math.max(yFor(band.low, line, h) - top, 1)} fill={color} opacity={0.11} />
}

/** One metric's "Last 7 days … · usual …" under its chart. */
export function UsualLine({ metric, label, color, unit, format = (v) => fmtNumber(Math.round(v)) }: {
  metric: MetricUsual | undefined
  /** Only where a chart holds more than one metric. */
  label?: string
  color: string
  unit: string
  format?: (value: number) => string
}) {
  const text = usualText(metric, format, unit)
  if (!text) return null
  return (
    <span className="usual-line">
      {label && (
        <>
          <span className="line-swatch" style={{ background: color }} />
          <span className="usual-name">{label}</span>
        </>
      )}
      {text}
    </span>
  )
}

/** What the band is, once for the whole screen and only when there is one. */
export function UsualExplained({ usual }: { usual?: MetricsUsual }) {
  const drawn = ['resting_heart_rate', 'hrv_sdnn', 'respiratory_rate', 'spo2', 'wrist_temperature']
  if (!drawn.some((m) => usual?.metrics[m]?.usual.median != null)) return null
  return (
    <p className="usual-note">
      {t(
        'The shaded band is your own usual range: where most of your days lay in the four weeks before the last seven days. Ordinary days fall outside it too. It is a description, not a health check.',
      )}
    </p>
  )
}

type NightMetric = 'respiratory_rate' | 'spo2' | 'wrist_temperature'

function NightChart({ days, usual, metric, title, unit, figure, value }: {
  days: HealthMetricsDay[]
  usual?: MetricsUsual
  metric: NightMetric
  title: string
  unit: string
  /** The bare number, and the number with its unit. */
  figure: (v: number) => string
  value: (v: number) => string
}) {
  const values = days.map((d) => d[metric] ?? null)
  const hover = useChartHover(days.length, 'point')
  const at = hover.index != null ? nearestReading(days, hover.index, (d) => d[metric] != null) : null
  const present = values.filter((v): v is number => v != null)
  // One reading is a dot, not a line; the same rule as weight and VO2 max.
  if (present.length < 2) return null
  const W = 480
  const H = 110
  const band = usualBand(days, usual, metric)
  const line = linePath(values, { w: W, h: H, connectGaps: true, ...chartDomain(values, band) })
  const px = (i: number) => (i * W) / (days.length - 1)

  return (
    <div className="chart-card">
      <div className="chart-head">
        <SectionLabel>{title}</SectionLabel>
        <span className="mono-meta">{value(present[present.length - 1])}</span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={title}>
          <UsualArea band={band} line={line} w={W} h={H} count={days.length} color={NIGHT_COLOR} />
          <GridLines w={W} h={H} rows={2} />
          <path d={line.path} fill="none" stroke={NIGHT_COLOR} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          {at != null && (
            <>
              <Crosshair x={px(at)} h={H} />
              <circle cx={px(at)} cy={yFor(values[at]!, line, H)} r={4} fill={NIGHT_COLOR} stroke="var(--card-deep)" strokeWidth="2" />
            </>
          )}
        </svg>
        <ChartTooltip index={at} count={days.length} mode="point">
          {at != null && (
            <>
              <span className="tip-date">{fmtDay(days[at].date)}</span>
              <TipRow color={NIGHT_COLOR} label={title} value={value(values[at]!)} />
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="usual-lines">
        <UsualLine metric={usual?.metrics[metric]} color={NIGHT_COLOR} unit={unit} format={figure} />
      </div>
    </div>
  )
}

/** The three small charts, each only when the range has readings for it. */
export function NightlyCharts({ days, usual }: { days: HealthMetricsDay[]; usual?: MetricsUsual }) {
  const units = useUnits()
  const one = (v: number) => fmtNumber(v, 1)
  const has = (metric: NightMetric) => days.filter((d) => d[metric] != null).length > 1
  if (!has('respiratory_rate') && !has('spo2') && !has('wrist_temperature')) return null
  const shared = { days, usual }
  return (
    <div className="night-grid">
      <NightChart {...shared} metric="respiratory_rate" title={t('Breathing rate')} unit={t('breaths/min')}
        figure={one} value={(v) => `${one(v)} ${t('breaths/min')}`} />
      <NightChart {...shared} metric="spo2" title={t('Blood oxygen')} unit="%"
        figure={one} value={(v) => `${one(v)} %`} />
      <NightChart {...shared} metric="wrist_temperature" title={t('Wrist temperature')} unit={temperatureUnit(units)}
        figure={(v) => one(temperatureValue(v, units))} value={(v) => fmtTemperature(v, units)} />
    </div>
  )
}
