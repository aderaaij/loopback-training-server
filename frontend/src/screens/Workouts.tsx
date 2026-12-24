import { Brain, PersonSimpleRun, UploadSimple } from '@phosphor-icons/react'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BestEffortsCard } from '../components/BestEfforts'
import { ImportWorkoutsModal } from '../components/ImportWorkoutsModal'
import { usePageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNote, Loading } from '../components/ui'
import { ACTIVITY_FILTERS, activityMeta, effortColor, sourceMeta } from '../lib/activity'
import { fmtDayPast, fmtDistance, fmtDuration, fmtKcal, fmtPaceWithUnit, todayKey } from '../lib/format'
import { t, tn } from '../lib/language'
import { useInfiniteWorkouts, useWorkoutSummary } from '../lib/queries'
import { useUnits } from '../lib/units'
import { monthRows } from '../lib/workoutTotals'
import '../styles/workouts.css'

function SummaryStrip() {
  const units = useUnits()
  const { data } = useWorkoutSummary('month')
  const today = todayKey()

  const tiles = useMemo(() => {
    if (!data || data.length === 0) return null
    // Rows are grouped by (period, activity_type).
    const rows = monthRows(data, today)
    const count = rows.reduce((n, r) => n + r.count, 0)
    const energy = rows.reduce((n, r) => n + (r.total_energy_burned ?? 0), 0)
    const run = rows.find((r) => r.activity_type === 'running')
    const pace =
      run?.total_duration && run.total_distance && run.total_distance > 0
        ? run.total_duration / (run.total_distance / 1000)
        : null
    return [
      { label: t('This month'), value: tn('{n} workout', '{n} workouts', count) },
      { label: t('Run distance'), value: run?.total_distance ? fmtDistance(run.total_distance, units, 1) : '—' },
      { label: t('Avg run pace'), value: pace ? fmtPaceWithUnit(pace, units) : '—' },
      { label: t('Energy'), value: energy > 0 ? fmtKcal(energy) : '—' },
    ]
  }, [data, units, today])

  if (!tiles) return null
  return (
    <div className="wo-summary-grid">
      {tiles.map((tile) => (
        <div className="wo-summary-tile" key={tile.label}>
          <div className="label">{tile.label}</div>
          <div className="value">{tile.value}</div>
        </div>
      ))}
    </div>
  )
}

export function Workouts() {
  const units = useUnits()
  const navigate = useNavigate()
  const [typeFilter, setTypeFilter] = useState<string | undefined>(undefined)
  const [importing, setImporting] = useState(false)

  const query = useInfiniteWorkouts(typeFilter)
  const workouts = useMemo(() => (query.data?.pages ?? []).flat(), [query.data])

  usePageHeader(t('Workouts'), typeFilter ? activityMeta(typeFilter).label.toLowerCase() : t('all activity types'))

  return (
    <div className="screen">
      <SummaryStrip />
      <BestEffortsCard />

      <div className="wo-filters">
        <button
          className={`filter-chip${typeFilter === undefined ? ' on' : ''}`}
          aria-pressed={typeFilter === undefined}
          onClick={() => setTypeFilter(undefined)}
        >
          {t('All')}
        </button>
        {ACTIVITY_FILTERS.map((type) => {
          const meta = activityMeta(type)
          return (
            <button
              key={type}
              className={`filter-chip${typeFilter === type ? ' on' : ''}`}
              aria-pressed={typeFilter === type}
              style={{ ['--chip-color' as string]: meta.color }}
              onClick={() => setTypeFilter(type)}
            >
              {meta.label}
            </button>
          )
        })}
        <button className="btn-ghost wo-import" onClick={() => setImporting(true)}>
          <UploadSimple size={15} />
          {t('Import workouts')}
        </button>
      </div>
      {importing && <ImportWorkoutsModal onClose={() => setImporting(false)} />}

      {query.error && <ErrorNote error={query.error} />}
      {query.isLoading && <Loading label={t('Loading workouts…')} />}

      {typeFilter && query.data && workouts.length === 0 && (
        <div className="card">
          <EmptyState icon={PersonSimpleRun} title={t('No workouts of this type')} />
        </div>
      )}

      {!typeFilter && query.data && workouts.length === 0 && (
        <div className="card">
          <EmptyState icon={PersonSimpleRun} title={t('No workouts yet')}>
            {t(
              'Workouts arrive automatically once the iOS app is installed and connected — every HealthKit session (Apple Watch, Strava, Hevy, Garmin, Bend) syncs here.',
            )}{' '}
            <button className="card-link" style={{ fontSize: 13 }} onClick={() => navigate('/welcome')}>
              {t('Set it up →')}
            </button>{' '}
            {t('No iPhone? Import FIT or GPX files with the button above.')}
          </EmptyState>
        </div>
      )}

      {workouts.length > 0 && (
        <div className="wo-table">
          <div className="wo-head">
            <span>{t('Activity')}</span>
            <span>{t('Date')}</span>
            <span className="hide-sm">{t('Duration')}</span>
            <span className="hide-sm">{t('Distance')}</span>
            <span className="hide-sm">{t('Source')}</span>
            <span style={{ textAlign: 'right' }}>{t('Effort')}</span>
          </div>
          {workouts.map((w) => {
            const meta = activityMeta(w.activity_type)
            const src = sourceMeta(w.source)
            return (
              <button className="wo-row" key={w.id} onClick={() => navigate(`/workouts/${w.id}`)}>
                <span className="wo-activity">
                  <span className="icon-tile" style={{ width: 36, height: 36, color: meta.color }}>
                    <meta.icon size={19} />
                  </span>
                  <span className="wo-name">{meta.label}</span>
                  {w.has_analysis && (
                    <span
                      className="wo-analysis"
                      role="img"
                      title={t('Has an analysis from your coach')}
                      aria-label={t('Has an analysis from your coach')}
                    >
                      <Brain size={15} />
                    </span>
                  )}
                </span>
                <span className="wo-cell">{fmtDayPast(w.start_date)}</span>
                <span className="wo-cell hide-sm">{fmtDuration(w.duration)}</span>
                <span className="wo-cell hide-sm">{w.total_distance ? fmtDistance(w.total_distance, units) : '—'}</span>
                <span className="wo-src hide-sm">
                  <span className="src-dot" style={{ background: src.color }} />
                  <span className="src-name">{src.name}</span>
                </span>
                <span className="wo-effort" style={{ color: effortColor(w.effort_score) }}>
                  {w.effort_score != null ? Math.round(w.effort_score) : '—'}
                </span>
              </button>
            )
          })}
        </div>
      )}

      {query.hasNextPage && (
        <div className="wo-loadmore">
          <button className="btn-ghost" disabled={query.isFetchingNextPage} onClick={() => query.fetchNextPage()}>
            {query.isFetchingNextPage ? t('Loading…') : t('Load more')}
          </button>
        </div>
      )}
    </div>
  )
}
