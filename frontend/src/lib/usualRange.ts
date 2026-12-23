/**
 * The athlete's usual range on a chart of daily metrics.
 *
 * The range itself comes from GET /api/health/metrics/usual
 * (backend/app/metrics_usual.py): the median of four weeks, minus and plus the
 * spread of their days. What is here is only where it goes on a chart, and the
 * line of text that goes with it. It is a description of the athlete's own
 * days: nothing here says whether a value is good, and no colour does either.
 */
import { t } from './language'
import type { MetricUsual, MetricsUsual } from './types'

export interface UsualBand {
  /** Index of the first day the band covers; it runs to the last one. */
  from: number
  low: number
  high: number
}

/**
 * The band for one metric, or null when it has none to show. It starts where
 * the usual's own four weeks start and not at the edge of the chart: over a
 * year, the range of last month says nothing about last winter.
 */
export function usualBand(days: { date: string }[], usual: MetricsUsual | undefined, metric: string): UsualBand | null {
  const range = usual?.metrics[metric]?.usual
  if (!usual || range?.low == null || range.high == null) return null
  const from = days.findIndex((d) => d.date >= usual.usual.start_date)
  return from < 0 ? null : { from, low: range.low, high: range.high }
}

/** The lowest and highest value a chart has to hold: its readings and the band. */
export function chartDomain(
  values: (number | null | undefined)[],
  band: UsualBand | null,
): { min?: number; max?: number } {
  const all = values.filter((v): v is number => v != null)
  if (all.length === 0) return {}
  if (band) all.push(band.low, band.high)
  return { min: Math.min(...all), max: Math.max(...all) }
}

/**
 * The domain stretched so that its line keeps to the upper or the lower half
 * of the chart. For two metrics in one chart: each has a scale of its own, so
 * their bands would otherwise lie on top of each other and mix into one block
 * that belongs to neither.
 */
export function inHalf(domain: { min?: number; max?: number }, half: 'upper' | 'lower'): { min?: number; max?: number } {
  const { min, max } = domain
  if (min == null || max == null) return domain
  const other = (max - min || 1) * 1.2
  return half === 'upper' ? { min: min - other, max } : { min, max: max + other }
}

/** "Last 7 days 54 · usual 50–56 bpm", as far as there are figures for it.
 *  Null for a metric without a single reading in those weeks. */
export function usualText(metric: MetricUsual | undefined, format: (value: number) => string, unit: string): string | null {
  if (!metric || metric.recent.readings + metric.usual.readings === 0) return null
  const { low, high } = metric.usual
  if (low == null || high == null) return t('Not enough readings yet for your usual range')
  const range = { low: format(low), high: format(high), unit }
  if (metric.recent.mean == null) return t('Usual {low}–{high} {unit}', range)
  return t('Last 7 days {recent} · usual {low}–{high} {unit}', { recent: format(metric.recent.mean), ...range })
}
