import { fmtDay, fmtDayYear } from '../lib/format'
import { t } from '../lib/language'
import { useDataCoverage } from '../lib/queries'
import type { DataKind } from '../lib/types'
import { ErrorNote, Loading } from './ui'

/** What a kind is called here. A function, so the words follow the language. */
function kindLabel(kind: DataKind): string {
  switch (kind) {
    case 'workouts':
      return t('Workouts')
    case 'sleep':
      return t('Sleep')
    case 'restingHeartRate':
      return t('Resting HR')
    case 'hrv':
      return t('HRV')
    case 'respiratoryRate':
      return t('Respiratory rate')
    case 'bloodOxygen':
      return t('Blood oxygen')
    case 'wristTemperature':
      return t('Wrist temperature')
    case 'steps':
      return t('Steps')
    case 'activeEnergy':
      return t('Active energy')
    case 'restingEnergy':
      return t('Resting energy')
    case 'weight':
      return t('Weight')
    case 'bodyFat':
      return t('Body fat')
    case 'leanMass':
      return t('Lean mass')
    case 'vo2Max':
      return t('VO2 max')
    case 'nutrition':
      return t('Nutrition')
  }
}

/** A day beside today's: without its year while it is this one. */
function day(iso: string, today: string): string {
  if (iso === today) return t('today')
  return iso.slice(0, 4) === today.slice(0, 4) ? fmtDay(iso) : fmtDayYear(iso)
}

/**
 * What has been arriving, per kind of data (GET /api/me/data-coverage). iOS
 * tells an app nothing about a permission that was refused, so the days are
 * all anyone here knows. The card shows them and calls nothing missing: no
 * colours, no warning, and what never arrived is one line, because most of it
 * was never tracked.
 */
export function DataCoverageCard() {
  const { data, error } = useDataCoverage()

  if (error) return <ErrorNote error={error} />
  if (!data) return <Loading />

  const arriving = data.kinds.filter((k) => k.lastDay != null)
  const absent = data.kinds.filter((k) => k.lastDay == null)

  if (arriving.length === 0) {
    return (
      <div className="profile-card coverage-card">
        <div className="coverage-note">
          {t('Nothing has arrived yet. Workouts and health data come from the iPhone app once it is connected.')}
        </div>
      </div>
    )
  }

  return (
    <div className="profile-card coverage-card">
      <table className="coverage-table">
        <thead>
          <tr>
            <th scope="col">{t('Data')}</th>
            <th scope="col">{t('Last {n} days', { n: data.windowDays })}</th>
            <th scope="col">{t('Latest')}</th>
            <th scope="col" className="coverage-since">
              {t('Since')}
            </th>
          </tr>
        </thead>
        <tbody>
          {arriving.map((k) => (
            <tr key={k.kind}>
              <th scope="row">{kindLabel(k.kind)}</th>
              <td>{t('{n} of {total}', { n: k.recentDays, total: data.windowDays })}</td>
              <td>{day(k.lastDay ?? '', data.today)}</td>
              <td className="coverage-since">{fmtDayYear(k.firstDay)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="coverage-note">
        {absent.length > 0 && (
          <p>
            {t('Not received so far: {list}. That is as it should be for anything you do not track.', {
              list: absent.map((k) => kindLabel(k.kind)).join(', '),
            })}
          </p>
        )}
        <p>
          {t('If something you do track has stopped, look at what the app syncs in its settings, and at what it may read in the Health app on your iPhone.')}
        </p>
      </div>
    </div>
  )
}
