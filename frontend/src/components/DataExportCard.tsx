import { DownloadSimple } from '@phosphor-icons/react'
import { useEffect, useRef, useState } from 'react'
import { ApiError, api } from '../lib/api'
import { fileNameOf, receive, saveFile } from '../lib/download'
import { fmtBytes } from '../lib/format'
import { t } from '../lib/language'

type State =
  | { step: 'idle' }
  | { step: 'busy'; bytes: number }
  | { step: 'done'; bytes: number }
  | { step: 'failed'; error: unknown }

function failure(error: unknown): string {
  if (error instanceof ApiError) {
    return error.status === 429 ? t('That was a lot of downloads in a short time. Try again in ten minutes.') : error.message
  }
  // The server answers before it has read everything, so a failure halfway
  // arrives as a connection that stops.
  return t('The download broke off and nothing was saved. Try again.')
}

/**
 * Everything stored for the athlete, as a zip (GET /api/me/export). The size
 * is not known beforehand, since the server packs the file while sending it,
 * so the card says how much has arrived and not how much is left.
 */
export function DataExportCard() {
  const [state, setState] = useState<State>({ step: 'idle' })
  const running = useRef<AbortController | null>(null)
  const busy = state.step === 'busy'

  // Leaving the page ends the download; nothing would be there to save it.
  useEffect(() => () => running.current?.abort(), [])

  async function download() {
    const control = new AbortController()
    running.current = control
    setState({ step: 'busy', bytes: 0 })
    try {
      const res = await api.stream('/api/me/export', control.signal)
      const blob = await receive(res, (bytes) => {
        if (!control.signal.aborted) setState({ step: 'busy', bytes })
      })
      if (control.signal.aborted) return
      saveFile(blob, fileNameOf(res, 'loopback-export.zip'))
      setState({ step: 'done', bytes: blob.size })
    } catch (error) {
      if (!control.signal.aborted) setState({ step: 'failed', error })
    }
  }

  function cancel() {
    running.current?.abort()
    setState({ step: 'idle' })
  }

  return (
    <div className="profile-card">
      <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
        <DownloadSimple size={19} />
      </span>
      <div style={{ flex: 1, minWidth: 160 }}>
        <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
          {t('Download my data')}
        </div>
        <div className="mono-meta" style={{ marginTop: 3 }}>
          {t('a zip with your workouts, routes, health data, plans and notes, in formats other programs can read')}
        </div>
      </div>
      {busy ? (
        <button className="btn-ghost" style={{ padding: '9px 16px', fontSize: 13 }} onClick={cancel}>
          {t('Cancel')}
        </button>
      ) : (
        <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => void download()}>
          {state.step === 'failed' ? t('Try again') : t('Download')}
        </button>
      )}
      <div className="export-note">
        <div role="status">
          {state.step === 'busy' &&
            (state.bytes === 0
              ? t('Preparing…')
              : t('{size} received · keep this page open until it is done', { size: fmtBytes(state.bytes) }))}
          {state.step === 'done' && t('Done: {size}, with your other downloads.', { size: fmtBytes(state.bytes) })}
          {state.step === 'failed' && <span style={{ color: 'var(--red)' }}>{failure(state.error)}</span>}
        </div>
        {t('The file shows where you live: your GPS routes are in it, next to your health history, and it is not encrypted. Keep it somewhere private.')}
      </div>
    </div>
  )
}
