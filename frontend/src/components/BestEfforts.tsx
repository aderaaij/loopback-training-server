import { Trophy } from '@phosphor-icons/react'
import { useNavigate } from 'react-router-dom'
import { fmtDay, fmtDayYear, fmtDuration, fmtPaceWithUnit } from '../lib/format'
import { t, tn } from '../lib/language'
import { useBestEfforts } from '../lib/queries'
import type { BestEffort } from '../lib/types'
import { useUnits } from '../lib/units'
import { SectionLabel } from './ui'

/** What "recent" means on this card, in days. */
const RECENT_DAYS = 90

/** The distances by their names, which are the same in km and in miles. */
function distanceLabel(key: string): string {
  switch (key) {
    case '1k':
      return t('1 km')
    case '5k':
      return t('5 km')
    case '10k':
      return t('10 km')
    case 'half_marathon':
      return t('Half marathon')
    case 'marathon':
      return t('Marathon')
    default:
      return key
  }
}

function EffortCell({ effort, withYear, isNew }: { effort: BestEffort | null; withYear: boolean; isNew?: boolean }) {
  const units = useUnits()
  const navigate = useNavigate()
  if (!effort) return <span className="be-none">—</span>
  const day = withYear ? fmtDayYear(effort.workout.start_date) : fmtDay(effort.workout.start_date)
  return (
    <button
      className="be-effort"
      title={effort.workout.title ?? undefined}
      onClick={() => navigate(`/workouts/${effort.workout.id}`)}
    >
      <span className="be-time">
        {fmtDuration(effort.time)}
        {isNew && (
          <span className="be-new">
            <Trophy size={11} weight="fill" />
            {t('New best')}
          </span>
        )}
      </span>
      <span className="be-sub">
        {fmtPaceWithUnit(effort.pace, units)} · {day}
      </span>
    </button>
  )
}

/**
 * The athlete's fastest 1 km to marathon: over every run next to the last 90
 * days, each linking to the run it came from. The server reads them from the
 * runs' kilometre splits (backend/app/best_efforts.py).
 *
 * Shows nothing for an account without runs: the screen has its own empty
 * state for that, and someone who only lifts has no use for the card.
 */
export function BestEffortsCard() {
  const { data } = useBestEfforts(RECENT_DAYS)
  if (!data || data.runs === 0) return null

  const held = data.efforts.filter((e) => e.all_time)
  const withoutSplits = data.runs - data.runs_with_splits

  return (
    <div className="card be-card">
      <div className="be-title">
        <SectionLabel>{t('Best efforts')}</SectionLabel>
      </div>
      {held.length === 0 ? (
        <div className="be-empty">
          {t(
            'No best efforts yet. They are read from the kilometre splits of runs recorded with GPS, and the shortest is 1 km.',
          )}
        </div>
      ) : (
        <>
          <div className="be-head">
            <span>{t('Distance')}</span>
            <span>{t('All-time')}</span>
            <span>{t('Last {n} days', { n: RECENT_DAYS })}</span>
          </div>
          {held.map((e) => (
            <div className="be-row" key={e.distance}>
              <span className="be-distance">{distanceLabel(e.distance)}</span>
              <EffortCell effort={e.all_time} withYear />
              <EffortCell effort={e.recent} withYear={false} isNew={e.new_best} />
            </div>
          ))}
          <div className="be-foot">
            {t('The fastest stretch inside a run, on the clock, measured along its kilometre splits.')}
            {withoutSplits > 0 &&
              ` ${tn(
                '{n} run without GPS splits is not counted.',
                '{n} runs without GPS splits are not counted.',
                withoutSplits,
              )}`}
          </div>
        </>
      )}
    </div>
  )
}
