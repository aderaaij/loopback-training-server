/**
 * Nutrition cards for the Health screen.
 *
 * Colour: carbs / protein / fat are a fixed categorical triple — assigned by
 * nutrient, never by rank, so filtering a range never repaints a macro. The
 * steps are darker than the app's --amber/--teal/--purple tokens because those
 * sit above the dark-mode lightness band; these were validated for lightness,
 * chroma, CVD separation (worst adjacent ΔE 15.9) and contrast against --card.
 * ENERGY_IN / ENERGY_OUT are a second validated pair (worst ΔE 22.6 deutan,
 * 28.4 normal) — warm/cool on purpose, so the two sides of the balance read as
 * opposites rather than as two members of one series.
 * The values are in themes.css, one set for dark and one for light (there the
 * protein step is darker, worst adjacent ΔE 13.2; the pair serves both), and
 * tests/themes.test.ts checks them on the cards of all six themes.
 *
 * Deliberately NO dual-axis chart: intake and body weight are different scales,
 * so they get separate cards (weight already has one on this screen) rather
 * than two y-axes on one plot. Intake and expenditure ARE the same scale
 * (kcal), which is exactly why they belong on one axis in one card.
 */
import { ForkKnife } from '@phosphor-icons/react'
import { ChartTooltip, Crosshair, GridLines, TipRow, nearestReading, useChartHover } from './charts'
import { EmptyState, SectionLabel } from './ui'
import { everyDay } from '../lib/everyDay'
import { fmtDay, fmtDistance, fmtNumber, fmtWeight, todayKey, weightValue } from '../lib/format'
import { t, tn } from '../lib/language'
import { useUnits } from '../lib/units'
import type { HealthMetricsDay, NutritionDay, NutritionPeriod } from '../lib/types'

const MACROS = [
  { key: 'carbs_g' as const, color: 'var(--macro-carbs)' },
  { key: 'protein_g' as const, color: 'var(--macro-protein)' },
  { key: 'fat_g' as const, color: 'var(--macro-fat)' },
]

function macroLabel(key: (typeof MACROS)[number]['key']): string {
  switch (key) {
    case 'carbs_g':
      return t('Carbs')
    case 'protein_g':
      return t('Protein')
    case 'fat_g':
      return t('Fat')
  }
}

/** The two sides of the energy balance. Warm = in, cool = out. */
const ENERGY_IN = 'var(--energy-in)'
const ENERGY_OUT = 'var(--energy-out)'

/** Athlete protein target, g per kg bodyweight — the band the chart shades. */
const PROTEIN_BAND = { lo: 1.6, hi: 2.0 }

const round = (v: number, d = 0) => Number(v.toFixed(d))
const signed = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(round(v))}`

function mean(values: number[]): number | null {
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : null
}

/**
 * The most logged days a nutrition chart draws: the newest ones in the range.
 *
 * Nutrition charts plot *logged* days, one bar each, and unlike the health
 * charts they are not bucketed into weeks: a weekly mean over 2 logged days is
 * an anecdote wearing the costume of a summary, and the per-day pairing behind
 * the energy balance would have to be undone to build it. So the long range
 * needs a cap to stay legible. 91 is every day of the 90d range (today and the
 * 90 before it), which leaves 30d and 90d whole; only 1y can run into it, and
 * someone who logs most days does.
 *
 * The cap is on the bars and nothing else. The averages beside them are taken
 * over every logged day in the selected range: taken over the drawn days they
 * read the same at 90d and at 1y, since both drew the same newest days. When
 * a chart draws fewer days than its average covers, its legend says so.
 */
const MAX_BARS = 91

function MacroChart({ days }: { days: NutritionDay[] }) {
  // Every logged day in the range backs the averages; the newest are drawn.
  const logged = days.filter((d) => MACROS.some((m) => d[m.key] != null))
  const withMacros = logged.slice(-MAX_BARS)
  // Before the early return — the hook count must not depend on the data.
  const hover = useChartHover(withMacros.length)
  const hovered = hover.index != null ? withMacros[hover.index] : null
  if (withMacros.length === 0) return null

  const W = 1080
  const H = 190
  const GAP = 2 // surface gap between stacked segments
  const bw = W / withMacros.length
  const total = (d: NutritionDay) => MACROS.reduce((a, m) => a + (d[m.key] ?? 0), 0)
  const max = Math.max(...withMacros.map(total), 1)
  const avgTotal = mean(logged.map(total))

  // Half width: the balance chart above owns the full-width slot now, and the
  // macro stack survives the squeeze (21 slots at ~25px) better than the
  // protein dots beside it would.
  return (
    <div className="chart-card">
      <div className="chart-head">
        <SectionLabel>{t('Macros · grams per day')}</SectionLabel>
        <div className="hm-legend">
          {MACROS.map((m) => {
            const avg = mean(logged.map((d) => d[m.key]).filter((v): v is number => v != null))
            return (
              <span key={m.key}>
                <span className="line-swatch" style={{ background: m.color }} />
                {macroLabel(m.key)}
                {avg != null && <span style={{ color: 'var(--muted)' }}> {round(avg)}g</span>}
              </span>
            )
          })}
        </div>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
          aria-label={tn(
            'Daily macronutrient grams for the last {n} logged day',
            'Daily macronutrient grams for the last {n} logged days',
            withMacros.length,
          )}>
          <GridLines w={W} h={H} rows={3} />
          {withMacros.map((d, i) => {
            const x = i * bw + bw * 0.16
            const width = bw * 0.68
            const dim = hover.index != null && hover.index !== i
            let y = H
            return (
              <g key={d.date} opacity={(d.partial ? 0.45 : 1) * (dim ? 0.4 : 1)}>
                {MACROS.map((m) => {
                  const grams = d[m.key]
                  if (grams == null || grams <= 0) return null
                  const h = (grams / max) * (H - 12)
                  if (h <= 0) return null
                  y -= h
                  const seg = <rect key={m.key} x={x} y={y} width={width} height={Math.max(h - GAP, 1)} rx={2} fill={m.color} />
                  y -= GAP
                  return seg
                })}
              </g>
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={withMacros.length}>
          {hovered && (
            <>
              <span className="tip-date">
                {fmtDay(hovered.date)}
                {hovered.partial && ` · ${t('partial')}`}
              </span>
              {MACROS.map((m) => (
                <TipRow key={m.key} color={m.color} label={macroLabel(m.key)}
                  value={hovered[m.key] != null ? `${round(hovered[m.key]!)} g` : '—'} />
              ))}
              <TipRow label={t('Total')}
                value={`${round(MACROS.reduce((a, m) => a + (hovered[m.key] ?? 0), 0))} g`} />
            </>
          )}
        </ChartTooltip>
      </div>
      {avgTotal != null && (
        <div className="chart-legend">
          <span className="cl" style={{ color: 'var(--muted)' }}>
            {logged.length > withMacros.length
              ? tn(
                  '{total}g total per day on average over {n} logged day · most recent {shown} shown',
                  '{total}g total per day on average over {n} logged days · most recent {shown} shown',
                  logged.length,
                  { total: round(avgTotal), shown: withMacros.length },
                )
              : tn(
                  '{total}g total per day on average · {n} day shown',
                  '{total}g total per day on average · {n} days shown',
                  withMacros.length,
                  { total: round(avgTotal) },
                )}
          </span>
        </div>
      )}
    </div>
  )
}

type EnergyRow = {
  day: NutritionDay
  intake: number
  active: number | null
  basal: number | null
  /** active + basal, or null when either is missing or the day isn't closed. */
  tdee: number | null
}

/**
 * Pair each logged day's intake against that day's expenditure.
 *
 * TDEE is active + basal and nothing else: active energy already includes
 * workout burn, so adding a session's own calories on top counts it twice.
 * A day missing basal gets no TDEE at all rather than falling back to active
 * alone — active is ~a third of the total here, so that fallback would invent
 * a ~2000 kcal deficit out of a missing column.
 *
 * Health metrics carry no `partial` flag (unlike nutrition), so a day still in
 * progress stores only the hours elapsed and reads as a genuinely low-burn day.
 * Today is therefore excluded from the expenditure side — its intake bar still
 * shows, it just gets no burn line to be measured against.
 */
function pairEnergy(days: NutritionDay[], metrics: HealthMetricsDay[]): EnergyRow[] {
  const today = todayKey()
  const byDate = new Map(metrics.map((m) => [m.date, m]))
  return days
    .filter((d) => d.energy_kcal != null)
    .map((day) => {
      const m = byDate.get(day.date)
      const active = m?.active_energy_burned ?? null
      const basal = m?.basal_energy_burned ?? null
      const closed = day.date < today
      return {
        day,
        intake: day.energy_kcal!,
        active,
        basal,
        tdee: closed && active != null && basal != null ? active + basal : null,
      }
    })
}

/**
 * Energy in against energy out, day by day — the "how much leeway did I have?"
 * chart.
 *
 * Bars are food logged, ticks are energy burned, and the shaded gap between
 * them is the balance. The gap wears the colour of whichever side is larger,
 * so direction is encoded twice (position AND hue) and neither colour has to
 * carry a verdict: for a runner a deficit is not automatically good news, so
 * green/red would editorialise a number the athlete has to interpret in
 * context.
 *
 * Degrades to a plain intake chart when nothing has a TDEE — which is the
 * state of any install whose app build predates basal-energy sync.
 */
function EnergyBalanceChart({ days, metrics }: { days: NutritionDay[]; metrics: HealthMetricsDay[] }) {
  // Every logged day in the range backs the average; the newest are drawn.
  const inRange = pairEnergy(days, metrics)
  const rows = inRange.slice(-MAX_BARS)
  // Before the early return — the hook count must not depend on the data.
  const hover = useChartHover(rows.length)
  const hovered = hover.index != null ? rows[hover.index] : null
  if (rows.length === 0) return null

  const W = 1080
  const H = 200
  const bw = W / rows.length
  const max = Math.max(...rows.flatMap((r) => [r.intake, r.tdee ?? 0]), 1)
  const y = (v: number) => H - 10 - (v / max) * (H - 26)

  // Averaged over days that hold BOTH a complete intake and a complete TDEE —
  // never by differencing an intake average against a TDEE average, which
  // silently compares a 5-day mean against a 21-day one. And over every such
  // day in the selected range, not only the drawn ones (see MAX_BARS).
  const paired = inRange.filter((r) => !r.day.partial && r.tdee != null)
  const avgBalance = mean(paired.map((r) => r.intake - r.tdee!))
  const hasBurn = rows.some((r) => r.tdee != null)

  return (
    <div className="chart-card" style={{ gridColumn: 'span 2' }}>
      <div className="chart-head">
        <SectionLabel>{t('Energy in vs out · kcal per day')}</SectionLabel>
        <div className="hm-legend">
          <span>
            <span className="line-swatch" style={{ background: ENERGY_IN }} />
            {t('Food logged')}
          </span>
          {hasBurn && (
            <span>
              <span className="line-swatch" style={{ background: ENERGY_OUT }} />
              {t('Burned · active + resting')}
            </span>
          )}
          {avgBalance != null && (
            <span style={{ color: 'var(--text-3)' }}>
              {tn(
                '{balance} kcal/day over {n} paired day',
                '{balance} kcal/day over {n} paired days',
                paired.length,
                { balance: signed(avgBalance) },
              )}
            </span>
          )}
        </div>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
          aria-label={t('Daily energy intake compared with energy burned, in kilocalories')}>
          <GridLines w={W} h={H} rows={3} />
          {/* A bullet chart, not a stacked one: the burn is the container and the
              food is how much of it got filled. Shading the in-between as its own
              block instead made the gap read as a second stacked segment, i.e. as
              something ADDED to intake rather than the room left above it. */}
          {rows.map((r, i) => {
            const ghostW = bw * 0.72
            const ghostX = i * bw + (bw - ghostW) / 2
            const barW = ghostW * 0.56
            const barX = i * bw + (bw - barW) / 2
            const base = H - 10
            const yIntake = y(r.intake)
            const yTdee = r.tdee != null ? y(r.tdee) : null
            const dim = hover.index != null && hover.index !== i
            return (
              <g key={r.day.date} opacity={(r.day.partial ? 0.45 : 1) * (dim ? 0.4 : 1)}>
                {yTdee != null && (
                  <>
                    <rect x={ghostX} y={yTdee} width={ghostW} height={base - yTdee} rx={4}
                      fill={ENERGY_OUT} opacity={0.22} />
                    {/* Crisp cap so the burn level itself stays readable, not just
                        the block's rough height. */}
                    <rect x={ghostX} y={yTdee} width={ghostW} height={3} rx={1.5} fill={ENERGY_OUT} />
                  </>
                )}
                {/* 2px surface ring so the bar separates from the block behind it. */}
                <rect x={barX} y={yIntake} width={barW} height={base - yIntake} rx={4}
                  fill={ENERGY_IN} stroke="var(--card-deep)" strokeWidth={2} />
              </g>
            )
          })}
        </svg>
        <ChartTooltip index={hover.index} count={rows.length}>
          {hovered && (
            <>
              <span className="tip-date">
                {fmtDay(hovered.day.date)}
                {hovered.day.partial && ` · ${t('still logging')}`}
              </span>
              <TipRow color={ENERGY_IN} label={t('Food logged')} value={`${round(hovered.intake)} kcal`} />
              {hovered.tdee != null ? (
                <>
                  <TipRow color={ENERGY_OUT} label={t('Burned')} value={`${round(hovered.tdee)} kcal`} />
                  <TipRow label={t('· active')} value={`${round(hovered.active!)}`} />
                  <TipRow label={t('· resting')} value={`${round(hovered.basal!)}`} />
                  <TipRow label={t('Balance')} value={`${signed(hovered.intake - hovered.tdee)} kcal`} />
                </>
              ) : (
                <span className="tip-note">
                  {hovered.day.date >= todayKey()
                    ? t("Today's burn is only the hours elapsed so far, so it isn't paired.")
                    : hovered.basal == null
                      ? t('Resting energy never synced for this day, so there is no total to compare against.')
                      : t('No energy data for this day.')}
                </span>
              )}
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="chart-legend">
        <span className="cl" style={{ color: 'var(--muted)' }}>
          {hasBurn
            ? t(
                'Self-reported intake under-reports and resting burn is an estimate, and both errors push the gap the same way — read the direction, not the number. Today is left out: its burn is only the hours elapsed so far.',
              )
            : t(
                "Showing intake only — resting energy hasn't synced for these days, and active energy alone is about a third of the real total, so pairing against it would invent a deficit.",
              )}
          {rows.some((r) => r.day.partial) && ` ${t('Dimmed days were still being logged.')}`}
          {inRange.length > rows.length &&
            ' ' +
              tn(
                'The bars are the most recent {shown} of {n} logged day in this range; the average is over all of them.',
                'The bars are the most recent {shown} of {n} logged days in this range; the average is over all of them.',
                inRange.length,
                { shown: rows.length },
              )}
        </span>
      </div>
    </div>
  )
}

function ProteinPerKgChart({ periods }: { periods: NutritionPeriod[] }) {
  const units = useUnits()
  // Every week in range, not a fixed 12: `periods` is already bounded by the
  // range toggle, and 52 dots on a line read fine where 52 bars would not.
  const withProtein = periods.filter((p) => p.protein_g_per_kg != null).slice(0, 52).reverse()
  // A week without a figure keeps its place, and the line runs across it.
  const weeks = everyDay(withProtein, 'period_start', 7)
  // Before the early return — the hook count must not depend on the data.
  const hover = useChartHover(weeks.length, 'point')
  const at = hover.index != null ? nearestReading(weeks, hover.index, (p) => p.protein_g_per_kg != null) : null
  const hovered = at != null ? weeks[at] : null
  if (withProtein.length === 0) return null

  const W = 480
  const H = 150
  const values = withProtein.map((p) => p.protein_g_per_kg!)
  // Dots on a non-zero scale, not bars: the interesting range is ~1.5-2.2 g/kg,
  // and bars (which must start at zero) would render every week the same
  // height. The target band supplies the reference a zero baseline would.
  const lo = Math.min(...values, PROTEIN_BAND.lo) - 0.25
  const hi = Math.max(...values, PROTEIN_BAND.hi) + 0.25
  const y = (v: number) => H - 8 - ((v - lo) / (hi - lo)) * (H - 26)
  const x = (i: number) => (weeks.length === 1 ? W / 2 : 14 + (i * (W - 28)) / (weeks.length - 1))
  const drawn = weeks.flatMap((p, i) => (p.protein_g_per_kg != null ? [{ week: p.period_start, v: p.protein_g_per_kg, i }] : []))
  const last = values[values.length - 1]

  return (
    <div className="chart-card">
      <div className="chart-head">
        <SectionLabel>{t('Protein per kg · weekly')}</SectionLabel>
        <span className="mono-meta">{fmtNumber(last, 2)} g/kg</span>
      </div>
      <div className="chart-hover" {...hover.bind}>
        <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} role="img"
          aria-label={t('Average protein intake per kilogram of bodyweight, by week')}>
          {/* Endurance-athlete target band, 1.6–2.0 g/kg */}
          <rect x={0} y={y(PROTEIN_BAND.hi)} width={W} height={Math.max(y(PROTEIN_BAND.lo) - y(PROTEIN_BAND.hi), 1)}
            fill="color-mix(in srgb, var(--green) 12%, transparent)" />
          <path d={`M0 ${y(PROTEIN_BAND.lo).toFixed(1)} H${W} M0 ${y(PROTEIN_BAND.hi).toFixed(1)} H${W}`}
            stroke="color-mix(in srgb, var(--green) 40%, transparent)" strokeWidth="1" strokeDasharray="3 3" fill="none" />
          {at != null && <Crosshair x={x(at)} h={H} />}
          <path
            d={drawn.map(({ v, i }) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join('')}
            fill="none"
            stroke="color-mix(in srgb, var(--green) 55%, transparent)"
            strokeWidth="2"
            strokeLinecap="round"
          />
          {drawn.map(({ week, v, i }) => (
            <circle key={week} cx={x(i)} cy={y(v)} r={at === i ? 6 : 4.5}
              fill={v >= PROTEIN_BAND.lo ? 'var(--green)' : 'var(--steel)'}
              // 2px surface ring so overlapping dots stay countable.
              stroke="var(--card-deep)" strokeWidth="2" />
          ))}
        </svg>
        <ChartTooltip index={at} count={weeks.length} mode="point">
          {hovered && (
            <>
              <span className="tip-date">{t('week of {date}', { date: fmtDay(hovered.period_start) })}</span>
              <TipRow color={hovered.protein_g_per_kg! >= PROTEIN_BAND.lo ? 'var(--green)' : 'var(--steel)'}
                label={t('Protein')} value={`${fmtNumber(hovered.protein_g_per_kg!, 2)} g/kg`} />
              {hovered.nutrition.protein_g != null && (
                <TipRow label={t('· per day')} value={`${round(hovered.nutrition.protein_g)} g`} />
              )}
              {hovered.body.weight_avg != null && (
                <TipRow label={t('· weight')} value={fmtWeight(hovered.body.weight_avg, units)} />
              )}
              <span className="tip-note">
                {hovered.days_logged < 4
                  ? t('{logged} of {total} days logged — a sample, not a summary', {
                      logged: hovered.days_logged,
                      total: hovered.days_in_period,
                    })
                  : t('{logged} of {total} days logged', {
                      logged: hovered.days_logged,
                      total: hovered.days_in_period,
                    })}
              </span>
            </>
          )}
        </ChartTooltip>
      </div>
      <div className="chart-legend">
        <span className="cl" style={{ color: 'var(--muted)' }}>
          {t('Shaded band = {low}–{high} g/kg, the usual range for an athlete in training', {
            low: fmtNumber(PROTEIN_BAND.lo, 1),
            high: fmtNumber(PROTEIN_BAND.hi, Number.isInteger(PROTEIN_BAND.hi) ? 0 : 1),
          })}
        </span>
      </div>
    </div>
  )
}

/** The numbers behind the charts — and the table view the charts need. */
function WeeklyTable({ periods }: { periods: NutritionPeriod[] }) {
  const units = useUnits()
  const withData = periods.filter((p) => p.days_logged > 0)
  // Capped for length, but the cap is stated rather than silent — a table that
  // quietly stops at 12 rows reads as "that is all the data there is".
  const rows = withData.slice(0, 12)
  if (rows.length === 0) return null

  return (
    <div className="chart-card" style={{ gridColumn: 'span 2' }}>
      <div className="chart-head">
        <SectionLabel>{t('Week by week')}</SectionLabel>
        <span className="mono-meta">
          {withData.length > rows.length
            ? t('most recent {shown} of {n} weeks', { shown: rows.length, n: withData.length })
            : t('intake · burn · body · load')}
        </span>
      </div>
      <div className="nut-table" role="table" aria-label={t('Weekly nutrition, energy balance, body weight and training load')}>
        <div className="nut-row nut-head" role="row">
          <span role="columnheader">{t('Week')}</span>
          <span role="columnheader">{t('Logged')}</span>
          <span role="columnheader">{t('In')}</span>
          <span role="columnheader">{t('Out')}</span>
          <span role="columnheader">{t('Balance')}</span>
          <span role="columnheader">{t('C / P / F')}</span>
          <span role="columnheader">g/kg</span>
          <span role="columnheader">{t('Weight')}</span>
          <span role="columnheader">{t('Training')}</span>
        </div>
        {rows.map((p) => {
          const n = p.nutrition
          const macros = MACROS.map((m) => (n[m.key] != null ? round(n[m.key]!) : '—')).join(' / ')
          const change = p.body.weight_change
          const exp = p.expenditure
          return (
            <div className="nut-row" role="row" key={p.period_start}>
              <span role="cell" className="mono-meta">{fmtDay(p.period_start)}</span>
              <span role="cell" className="mono-meta" style={{ color: p.days_logged < 4 ? 'var(--amber)' : undefined }}>
                {p.days_logged}/{p.days_in_period}
              </span>
              <span role="cell">{n.energy_kcal != null ? round(n.energy_kcal) : '—'}</span>
              <span role="cell" title={
                exp.tdee_kcal_avg != null
                  ? tn(
                      '{active} active + {resting} resting, over {n} day',
                      '{active} active + {resting} resting, over {n} days',
                      exp.days_with_tdee,
                      { active: round(exp.active_kcal_avg ?? 0), resting: round(exp.basal_kcal_avg ?? 0) },
                    )
                  : t('No day this week has both active and resting energy')
              }>
                {exp.tdee_kcal_avg != null ? round(exp.tdee_kcal_avg) : '—'}
              </span>
              {/* Averaged over paired days only, so it is not `In − Out` of the
                  two cells beside it whenever those cover different day sets —
                  the day count says how many days actually back it. */}
              <span role="cell" className="mono-meta" title={
                exp.days_with_balance > 0
                  ? tn(
                      'Averaged over the {n} day with both a complete intake and a complete burn',
                      'Averaged over the {n} days with both a complete intake and a complete burn',
                      exp.days_with_balance,
                    )
                  : t('No day this week has both a complete intake and a complete burn')
              }>
                {exp.balance_kcal_avg != null ? (
                  <>
                    {signed(exp.balance_kcal_avg)}
                    <span style={{ color: 'var(--faint)' }}> ·{t('{n}d', { n: exp.days_with_balance })}</span>
                  </>
                ) : (
                  '—'
                )}
              </span>
              <span role="cell">{macros}</span>
              <span role="cell">{p.protein_g_per_kg != null ? fmtNumber(p.protein_g_per_kg, 2) : '—'}</span>
              <span role="cell">
                {fmtWeight(p.body.weight_avg, units)}
                {change != null && (
                  <span style={{ color: change < 0 ? 'var(--green)' : 'var(--text-3)' }}>
                    {' '}
                    {change > 0 ? '+' : ''}
                    {fmtNumber(weightValue(change, units), 1)}
                  </span>
                )}
              </span>
              <span role="cell" className="mono-meta">
                {p.training.workouts > 0
                  ? `${p.training.workouts}× · ${p.training.distance_km != null ? fmtDistance(p.training.distance_km * 1000, units, 1) : '—'}`
                  : '—'}
              </span>
            </div>
          )
        })}
      </div>
      <div className="chart-legend">
        <span className="cl" style={{ color: 'var(--muted)' }}>
          {t(
            'Averages are per logged day; a low "Logged" count means the week is a sample, not a summary. Self-reported intake usually under-reports — read the trend, not the absolute total. "Out" is active + resting energy, which already includes workout burn.',
          )}
        </span>
      </div>
    </div>
  )
}

export function NutritionSection({
  days,
  periods,
  metrics,
}: {
  days: NutritionDay[]
  periods: NutritionPeriod[]
  metrics: HealthMetricsDay[]
}) {
  const hasAny = days.length > 0

  return (
    <>
      <div style={{ margin: '26px 0 14px' }}>
        <SectionLabel>{t('Nutrition')}</SectionLabel>
      </div>
      {!hasAny ? (
        <div className="card">
          <EmptyState icon={ForkKnife} title={t('No nutrition data in this range')}>
            {t(
              'Dietary energy and macros sync from HealthKit via the iOS app, written there by whichever food-logging app you use. Nothing has arrived for these dates yet.',
            )}
          </EmptyState>
        </div>
      ) : (
        <div className="health-grid">
          <EnergyBalanceChart days={days} metrics={metrics} />
          <MacroChart days={days} />
          <ProteinPerKgChart periods={periods} />
          <WeeklyTable periods={periods} />
        </div>
      )}
    </>
  )
}
