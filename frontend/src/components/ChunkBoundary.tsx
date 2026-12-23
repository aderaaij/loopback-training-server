import { Component, type ReactNode } from 'react'
import { ChunkError } from '../lib/chunks'
import { t } from '../lib/language'

/**
 * Stands in for a part of the dashboard that could not be loaded
 * (lib/chunks.ts). Any other error passes through: it is a bug, and saying
 * "could not be loaded" would hide it.
 */
export class ChunkBoundary extends Component<
  { children: ReactNode; resetKey?: string },
  { error: unknown; resetKey?: string }
> {
  state: { error: unknown; resetKey?: string } = { error: null, resetKey: this.props.resetKey }

  static getDerivedStateFromError(error: unknown) {
    return { error }
  }

  /** Another screen gets its own chance. */
  static getDerivedStateFromProps(props: { resetKey?: string }, state: { resetKey?: string }) {
    return props.resetKey === state.resetKey ? null : { error: null, resetKey: props.resetKey }
  }

  render() {
    const { error } = this.state
    if (error == null) return this.props.children
    if (!(error instanceof ChunkError)) throw error
    return (
      <div className="empty-state" role="alert">
        <div className="es-title">{t('This part of the dashboard could not be loaded')}</div>
        <div className="es-body">{t('The server may be out of reach for a moment.')}</div>
        <button className="btn-ghost" style={{ marginTop: 16 }} onClick={() => window.location.reload()}>
          {t('Reload the page')}
        </button>
      </div>
    )
  }
}
