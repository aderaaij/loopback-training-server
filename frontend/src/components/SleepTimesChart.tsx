/**
 * When the athlete slept: one bar per night from falling asleep to waking up,
 * evening at the top and morning at the bottom, with their usual times as two
 * dashed lines. Over the long ranges a bar is the average of a week.
 *
 * Every bar has the same colour. A late night is a bar further down, and that
 * is all the chart says about it. How the times are worked out is in
 * backend/app/sleep_timing.py.
 */
import { everyDay } from '../lib/everyDay'
import { fmtDay, fmtDurationLong, fmtHoursMinutes, fmtNumber } from '../lib/format'
import { t, tn } from '../lib/language'
import { useSleepNights } from '../lib/queries'
import { clockNear, clockText, hourScale, nightBar } from '../lib/sleepTiming'
import type { SleepNights } from '../lib/types'
import { ChartTooltip, TipRow, groupByWeek, useChartHover } from './charts'
import { ErrorNote, SectionLabel } from './ui'

const COLOR = 'var(--sleep-core)'

function usualText(typical: SleepNights['typical']): string {
  const { fell_asleep: asleep, woke_up: awake, nights } = typical
  if (asleep == null || awake == null) return t('Not enough nights yet for your usual times.')
  return tn(
    'Usually asleep at {asleep} (± {asleepSpread} min) and awake at {awake} (± {awakeSpread} min), over {n} night.',
    'Usually asleep at {asleep} (± {asleepSpread} min) and awake at {awake} (± {awakeSpread} min), over {n} nights.',
    nights,
    {
      asleep,
      awake,
      asleepSpread: typical.fell_asleep_spread_minutes ?? 0,
      awakeSpread: typical.woke_up_spread_minutes ?? 0,
    },
  )
}

function SleepTimes({ data, weekly }: { data: SleepNights; weekly: boolean }) {
  // Naps and half-recorded nights would stretch the chart to the afternoon.
  // Last night is always shown, also while the server still waits for it.
  const nights = data.nights.filter((n) => n.counted || n.date === data.end_date).reverse()
  const bars = weekly
    ? groupByWeek(nights, (n) => n.date).map((g) => nightBar(g.week, g.rows))
    : nights.map((n) => nightBar(n.date, [n]))
  // A night that was not recorded keeps its place, empty.
  const slots = everyDay(bars, 'key', weekly ? 7 : 1)
  const hover = useChartHover(slots.length)
  const hovered = hover.index != null ? slots[hover.index] : null
  if (bars.length === 0) return null

  const W = 1080
  const H = 190
  const { from, to, ticks } = hourScale(bars)
  const y = (minutes: number) => ((minutes - from) / (to - from)) * H
  const bw = W / slots.length
  const usual = [
    data.typical.fell_asleep && clockNear(data.typical.fell_asleep, bars[bars.length - 1].start),
    data.typical.woke_up && clockNear(data.typical.woke_up, bars[bars.length - 1].end),
  ].filter((m): m is number => typeof m === 'number' && m >= from && m <= to)

  return (
    <div className="chart-card sleep-times">
      <div className="chart-head">
        <SectionLabel>{weekly ? t('Sleep times · weekly average') : t('Sleep times')}</SectionLabel>
        {data.typical.fell_asleep && (
          <span className="mono-meta">
            {data.typical.fell_asleep} – {data.typical.woke_up}
          </span>
        )}
      </div>
      <div className="sleep-plot">
        <div className="sleep-hours" aria-hidden="true">
          {ticks.map((m) => (
            <span key={m} style={{ top: `${(y(m) / H) * 100}%` }}>
              {clockText(m)}
            </span>
          ))}
        </div>
        <div className="chart-hover" {...hover.bind}>
          <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t('Sleep times')}>
            <path d={ticks.map((m) => `M0 ${y(m).toFixed(1)} H${W}`).join(' ')} stroke="var(--grid-line)" strokeWidth="1" fill="none" />
            {slots.map((b, i) => b.nights > 0 && (
              <rect key={b.key} x={i * bw + bw * 0.2} y={y(b.start)} width={bw * 0.6} height={Math.max(y(b.end) - y(b.start), 1)}
                rx={3} fill={COLOR} opacity={hover.index != null && hover.index !== i ? 0.35 : 0.8} />
            ))}
            {usual.map((m, i) => (
              <path key={i} d={`M0 ${y(m).toFixed(1)} H${W}`} stroke="var(--text-3)" strokeWidth="1" strokeDasharray="6 5"
                vectorEffect="non-scaling-stroke" fill="none" />
            ))}
          </svg>
          <ChartTooltip index={hover.index} count={slots.length}>
            {hovered && (
              <>
                <span className="tip-date">
                  {weekly ? t('week of {date}', { date: fmtDay(hovered.key) }) : fmtDay(hovered.key)}
                </span>
                {hovered.nights > 0 ? (
                  <>
                    <TipRow label={t('Fell asleep')} value={clockText(hovered.start)} />
                    <TipRow label={t('Woke up')} value={clockText(hovered.end)} />
                    <TipRow label={t('Asleep')} value={fmtHoursMinutes(hovered.asleep)} />
                    <TipRow label={t('Awake')} value={fmtDurationLong(hovered.awake)} />
                    <TipRow label={t('Awakenings')} value={fmtNumber(hovered.awakenings, weekly ? 1 : 0)} />
                  </>
                ) : (
                  <span className="tip-note">{t('Nothing recorded.')}</span>
                )}
                {weekly && hovered.nights > 0 && (
                  <span className="tip-note">{tn('{n} night recorded', '{n} nights recorded', hovered.nights)}</span>
                )}
              </>
            )}
          </ChartTooltip>
        </div>
      </div>
      <p className="usual-note sleep-note">
        {usualText(data.typical)}{' '}
        {data.timezone_is_athletes
          ? t('Each night is in the time of where you slept, or of your home time zone ({zone}) when that is not known.', { zone: data.timezone })
          : t('Each night is in the time of where you slept, or of this browser’s time zone ({zone}) when that is not known. Set your own in Settings, under Calendar.', { zone: data.timezone })}
      </p>
    </div>
  )
}

/** Nothing at all for an athlete whose nights are not recorded. */
export function SleepTimesChart({ start, weekly }: { start: string; weekly: boolean }) {
  const { data, error } = useSleepNights(start)
  if (error) {
    return (
      <div className="chart-card sleep-times">
        <ErrorNote error={error} />
      </div>
    )
  }
  return data ? <SleepTimes data={data} weekly={weekly} /> : null
}
