import { UploadSimple } from '@phosphor-icons/react'
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { activityLabel } from '../lib/activity'
import { ApiError, api } from '../lib/api'
import { fmtDayPast, fmtDistance, fmtDuration } from '../lib/format'
import { t } from '../lib/language'
import { refreshWorkouts } from '../lib/queries'
import type { ImportedWorkout } from '../lib/types'
import { useUnits } from '../lib/units'
import { Modal } from './ui'

/** What the server takes at most (CEILING in backend/app/body_limit.py). */
const MAX_BYTES = 16 * 1024 * 1024

/** What can be picked for a file that does not say what it is. */
const CHOICES = ['running', 'walking', 'hiking', 'cycling', 'swimming', 'rowing', 'traditionalStrength', 'other']

interface Row {
  file: File
  state: 'waiting' | 'busy' | 'done' | 'failed'
  workouts: ImportedWorkout[]
  problem?: string
}

const isUndecided = (row: Row) => row.workouts.some((w) => w.outcome === 'needs_activity')

function outcomeText(outcome: ImportedWorkout['outcome']): string {
  switch (outcome) {
    case 'added':
      return t('Added')
    case 'already_there':
      return t('Already there')
    case 'filled_in':
      return t('Already there, route and splits added')
    case 'needs_activity':
      return t('What kind of workout is this?')
  }
}

const OUTCOME_COLOR: Record<ImportedWorkout['outcome'], string> = {
  added: 'var(--green)',
  already_there: 'var(--muted)',
  filled_in: 'var(--green)',
  needs_activity: 'var(--amber)',
}

/**
 * Workouts from files (POST /api/workouts/import). The files go one at a time:
 * the server reads each while the request waits, and a year of runs at once
 * would keep it from everything else. Closing the dialog stops after the file
 * that is on its way; sending a file again later adds nothing twice.
 */
export function ImportWorkoutsModal({ onClose }: { onClose: () => void }) {
  const units = useUnits()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const running = useRef<AbortController | null>(null)
  const [rows, setRows] = useState<Row[]>([])
  const [activity, setActivity] = useState('running')
  const busy = rows.some((r) => r.state === 'waiting' || r.state === 'busy')

  useEffect(() => () => running.current?.abort(), [])

  async function send(all: Row[], pick: (row: Row) => boolean, query: { activity_type?: string }) {
    const control = new AbortController()
    running.current = control
    const next = all.map((row) => (pick(row) ? { ...row, state: 'waiting' as const } : row))
    const put = (i: number, change: Partial<Row>) => {
      next[i] = { ...next[i], ...change }
      setRows([...next])
    }
    setRows([...next])
    for (let i = 0; i < next.length && !control.signal.aborted; i++) {
      if (next[i].state !== 'waiting') continue
      const { file } = next[i]
      if (file.size > MAX_BYTES) {
        put(i, { state: 'failed', problem: t('This file is larger than 16 MB. Unpack it and choose the files in it.') })
        continue
      }
      put(i, { state: 'busy' })
      try {
        const answer = await api.upload<{ workouts: ImportedWorkout[] }>('/api/workouts/import', file, query, control.signal)
        put(i, { state: 'done', workouts: answer.workouts })
      } catch (error) {
        if (control.signal.aborted) break
        put(i, {
          state: 'failed',
          workouts: [],
          problem: error instanceof ApiError ? error.detail : t('The file could not be sent. Try again.'),
        })
      }
    }
    refreshWorkouts(qc)
  }

  return (
    <Modal label={t('Import workouts')} onClose={onClose} width={520}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Import workouts')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 18px', lineHeight: 1.5 }}>
        {t(
          'From FIT or GPX files, which Garmin, Strava, Wahoo, Coros and most other apps can export. Choose as many as you like. A workout that is here already is not added again.',
        )}
      </div>

      <input
        ref={input}
        type="file"
        multiple
        // No `accept`: phones know no type for .fit and would not let one be chosen.
        aria-label={t('Choose files')}
        style={{ display: 'none' }}
        onChange={(e) => {
          const files = [...(e.target.files ?? [])]
          e.target.value = '' // so the same file can be chosen again
          const added = files.map((file): Row => ({ file, state: 'waiting', workouts: [] }))
          if (added.length > 0) void send([...rows, ...added], (row) => added.includes(row), {})
        }}
      />

      {rows.length > 0 && (
        <ul className="import-list">
          {rows.map((row, i) => (
            <li key={i}>
              <div className="import-name">{row.file.name}</div>
              {row.state === 'waiting' && <div className="import-meta">{t('Waiting…')}</div>}
              {row.state === 'busy' && <div className="import-meta">{t('Reading…')}</div>}
              {row.state === 'failed' && (
                <div className="import-meta" style={{ color: 'var(--red)' }}>
                  {row.problem}
                </div>
              )}
              {row.state === 'done' &&
                row.workouts.map((w, j) => {
                  const about = [
                    w.activity_type ? activityLabel(w.activity_type) : null,
                    fmtDayPast(w.start_date),
                    w.total_distance ? fmtDistance(w.total_distance, units) : fmtDuration(w.duration),
                  ]
                    .filter(Boolean)
                    .join(' · ')
                  return (
                    <div className="import-meta" key={j}>
                      <span style={{ color: OUTCOME_COLOR[w.outcome] }}>{outcomeText(w.outcome)}</span>
                      {w.workout_id ? (
                        <button className="import-open" onClick={() => navigate(`/workouts/${w.workout_id}`)}>
                          {about}
                        </button>
                      ) : (
                        <span>{about}</span>
                      )}
                    </div>
                  )
                })}
            </li>
          ))}
        </ul>
      )}
      <div role="status" className="import-status">
        {busy
          ? t('Importing {n} of {total}', {
              n: rows.filter((r) => r.state === 'done' || r.state === 'failed').length + 1,
              total: rows.length,
            })
          : rows.length > 0 && t('Finished')}
      </div>

      {!busy && rows.some(isUndecided) && (
        <div className="import-choice">
          <label htmlFor="import-activity">{t('Some files do not say what kind of workout they are. They are:')}</label>
          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <select
              id="import-activity"
              className="field-input"
              value={activity}
              onChange={(e) => setActivity(e.target.value)}
            >
              {CHOICES.map((type) => (
                <option key={type} value={type}>
                  {activityLabel(type)}
                </option>
              ))}
            </select>
            <button className="btn-accent" onClick={() => void send(rows, isUndecided, { activity_type: activity })}>
              {t('Import')}
            </button>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, marginTop: 18 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {busy ? t('Stop') : rows.length > 0 ? t('Done') : t('Cancel')}
        </button>
        <button
          className={rows.some(isUndecided) ? 'btn-ghost' : 'btn-accent'}
          style={{ flex: 1 }}
          disabled={busy}
          onClick={() => input.current?.click()}
        >
          <UploadSimple size={16} />
          {rows.length > 0 ? t('Choose more files') : t('Choose files')}
        </button>
      </div>
    </Modal>
  )
}
