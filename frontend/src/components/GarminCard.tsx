import { Watch } from '@phosphor-icons/react'
import { useState } from 'react'
import { ApiError } from '../lib/api'
import { relTime } from '../lib/format'
import { t, tn } from '../lib/language'
import { useConnectGarmin, useDisconnectGarmin, useGarmin, useGarminHealth, useSyncGarmin } from '../lib/queries'
import type { GarminState } from '../lib/types'
import { PreferenceToggle } from './PreferenceToggle'
import { ConfirmDialog, ErrorNote, Modal } from './ui'

/** Where Garmin Connect makes the key. */
const KEY_PAGE = 'https://connect.garmin.com/app/settings/personalApiToken'

/** In days; null is everything there is. */
const HISTORY = ['30', '365', 'all'] as const
type History = (typeof HISTORY)[number]

function ConnectGarminModal({ again, onClose }: { again: boolean; onClose: () => void }) {
  const connect = useConnectGarmin()
  const [key, setKey] = useState('')
  const [history, setHistory] = useState<History>('30')
  const labels: Record<History, string> = {
    '30': t('The last 30 days'),
    '365': t('The last year'),
    all: t('Everything'),
  }

  return (
    <Modal label={t('Connect Garmin Connect')} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          connect.mutate(
            { apiKey: key.trim(), days: history === 'all' ? null : Number(history) },
            { onSuccess: onClose },
          )
        }}
      >
        <h2 className="display" style={{ fontSize: 18, fontWeight: 600, margin: '0 0 8px' }}>
          {t('Connect Garmin Connect')}
        </h2>
        <ol className="garmin-steps">
          <li>
            <a href={KEY_PAGE} target="_blank" rel="noreferrer">
              {t('Open Personal API Token in Garmin Connect')}
            </a>
          </li>
          <li>{t('Make a key there and copy it. Choose how long it works; after that you need a new one.')}</li>
          <li>{t('Paste it here.')}</li>
        </ol>

        <label className="field-label" htmlFor="garmin-key">
          {t('Garmin key')}
        </label>
        <input
          id="garmin-key"
          className="field-input"
          type="password"
          autoComplete="off"
          autoFocus
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />

        {!again && (
          <>
            <label className="field-label" htmlFor="garmin-history" style={{ marginTop: 14 }}>
              {t('Workouts to bring in')}
            </label>
            <select
              id="garmin-history"
              className="field-input"
              value={history}
              onChange={(e) => setHistory(e.target.value as History)}
            >
              {HISTORY.map((h) => (
                <option key={h} value={h}>
                  {labels[h]}
                </option>
              ))}
            </select>
          </>
        )}

        <p className="garmin-note">
          {t('Garmin gives this key to you alone, for your own use. This server keeps it to fetch your data from Garmin, and whoever runs the server can read it.')}
        </p>

        {connect.error != null && <ErrorNote error={connect.error} />}
        <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
          <button type="button" className="btn-ghost" style={{ flex: 1, padding: 11 }} onClick={onClose}>
            {t('Cancel')}
          </button>
          <button
            type="submit"
            className="btn-accent"
            style={{ flex: 1, padding: 11 }}
            disabled={!key.trim() || connect.isPending}
          >
            {connect.isPending ? t('Checking…') : t('Connect')}
          </button>
        </div>
      </form>
    </Modal>
  )
}

function stateLine(state: GarminState): string {
  if (state.problem === 'key_refused') return t('Garmin no longer accepts the key. Make a new one to go on.')
  if (state.problem) return t('Garmin could not be reached. Trying again later.')
  const added = tn('{n} workout so far', '{n} workouts so far', state.workoutsAdded)
  if (state.syncing) {
    return state.health ? t('Fetching your data… {added}', { added }) : t('Fetching workouts… {added}', { added })
  }
  return state.lastSyncedAt
    ? t('Last checked {when} · {added}', { when: relTime(state.lastSyncedAt), added })
    : added
}

/** Whether sleep and the daily figures come from Garmin as well. */
function GarminHealthCard({ on }: { on: boolean }) {
  const save = useGarminHealth()
  return (
    <div className="profile-card">
      <div style={{ flex: 1, minWidth: 160 }}>
        <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
          {t('Health data from Garmin')}
        </div>
        <div className="mono-meta" style={{ marginTop: 3 }}>
          {t('sleep, heart rate, steps, weight and food · leave this off if the iPhone app sends them')}
        </div>
      </div>
      <PreferenceToggle
        values={['off', 'on'] as const}
        labels={{ off: t('Off'), on: t('On') }}
        value={(save.isPending ? save.variables : on) ? 'on' : 'off'}
        onChange={(v) => {
          if (!save.isPending && (v === 'on') !== on) save.mutate(v === 'on')
        }}
        label={t('Health data from Garmin')}
      />
      {save.error != null && <ErrorNote error={save.error} />}
    </div>
  )
}

/** Workouts from a Garmin watch, by way of Garmin Connect (/api/me/garmin). */
export function GarminCard() {
  const garmin = useGarmin()
  const sync = useSyncGarmin()
  const disconnect = useDisconnectGarmin()
  const [connecting, setConnecting] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const state = garmin.data
  const refused = state?.problem === 'key_refused'
  // A server from before this has no such page.
  if (garmin.error instanceof ApiError && garmin.error.status === 404) return null

  return (
    <>
    <div className="profile-card">
      <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
        <Watch size={19} />
      </span>
      <div style={{ flex: 1, minWidth: 160 }}>
        <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
          Garmin Connect <span className="t-coach">{t('Beta')}</span>
        </div>
        <div className="mono-meta" style={{ marginTop: 3, color: refused ? 'var(--red)' : undefined }} role="status">
          {state?.connected ? stateLine(state) : t('for a Garmin watch: your workouts come in by themselves')}
        </div>
      </div>
      {state && !state.connected && (
        <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setConnecting(true)}>
          {t('Connect')}
        </button>
      )}
      {state?.connected && (
        <>
            {refused ? (
              <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setConnecting(true)}>
                {t('Enter a new key')}
              </button>
            ) : (
              <button
                className="btn-ghost"
                style={{ padding: '9px 16px', fontSize: 13 }}
                disabled={sync.isPending || state.syncing || state.problem != null}
                onClick={() => sync.mutate()}
              >
                {t('Check now')}
              </button>
            )}
            <button className="btn-ghost" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setLeaving(true)}>
              {t('Disconnect')}
            </button>
          </>
        )}
        {(garmin.error ?? sync.error) != null && <ErrorNote error={garmin.error ?? sync.error} />}

        {connecting && <ConnectGarminModal again={state?.connected === true} onClose={() => setConnecting(false)} />}
        {leaving && (
          <ConfirmDialog
            title={t('Disconnect Garmin Connect?')}
            body={t('The server forgets your key and stops fetching. What is here stays. You can also delete the key in Garmin Connect.')}
            confirmLabel={t('Disconnect')}
            busy={disconnect.isPending}
            error={disconnect.error}
            onCancel={() => {
              disconnect.reset()
              setLeaving(false)
            }}
            onConfirm={() => disconnect.mutate(undefined, { onSuccess: () => setLeaving(false) })}
          />
        )}
      </div>
      {state?.connected && <GarminHealthCard on={state.health} />}
    </>
  )
}
