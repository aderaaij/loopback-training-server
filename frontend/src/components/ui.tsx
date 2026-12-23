import { Warning } from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { type ReactNode, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { statusChip, statusLabel } from '../lib/activity'
import { t } from '../lib/language'

export function SectionLabel({ children }: { children: ReactNode }) {
  return <span className="section-label">{children}</span>
}

export function StatusPill({ status }: { status: string | null | undefined }) {
  if (!status) return null
  const { color, bg } = statusChip(status)
  return (
    <span className="status-pill" style={{ color, background: bg }}>
      {statusLabel(status)}
    </span>
  )
}

export function ConflictPill() {
  return (
    <span className="conflict-pill">
      <Warning size={12} weight="fill" />
      {t('Conflict')}
    </span>
  )
}

export function IconTile({
  icon: IconCmp,
  color,
  size = 40,
  iconSize = 21,
}: {
  icon: Icon
  color: string
  size?: number
  iconSize?: number
}) {
  return (
    <span className="icon-tile" style={{ width: size, height: size, color }}>
      <IconCmp size={iconSize} />
    </span>
  )
}

export function EmptyState({
  icon: IconCmp,
  title,
  children,
}: {
  icon: Icon
  title: string
  children?: ReactNode
}) {
  return (
    <div className="empty-state">
      <IconCmp size={34} color="var(--faint)" />
      <div className="es-title">{title}</div>
      {children && <div className="es-body">{children}</div>}
    </div>
  )
}

export function Loading({ label }: { label?: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '40px 0', justifyContent: 'center' }}>
      <span className="spinner" />
      {label && <span style={{ fontSize: 13, color: 'var(--muted)' }}>{label}</span>}
    </div>
  )
}

export function ErrorNote({ error }: { error: unknown }) {
  const msg = error instanceof Error ? error.message : t('Something went wrong')
  return (
    <div className="error-note">
      <Warning size={16} weight="fill" />
      {msg}
    </div>
  )
}

/**
 * A dialog over the page. The browser's own `<dialog>`, opened as a modal, so
 * the keyboard stays inside it, Escape closes it and a screen reader is told
 * what it is. Focus goes back to what opened it.
 */
export function Modal({
  label,
  onClose,
  children,
  width = 420,
}: {
  /** What a screen reader calls the dialog: its title. */
  label: string
  onClose: () => void
  children: ReactNode
  width?: number
}) {
  const ref = useRef<HTMLDialogElement>(null)
  // Read while rendering: by the time an effect runs, an autoFocus field has it.
  const [opener] = useState(() => document.activeElement)
  // A press that began on a field and ended outside the box is a text selection.
  const pressedOutside = useRef(false)

  useLayoutEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    const field = dialog.contains(document.activeElement) ? document.activeElement : null
    dialog.showModal()
    // Opening moves focus to the first button; keep the field that asked for it.
    if (field instanceof HTMLElement) field.focus()
  }, [])

  // After the dialog has left the page: what is behind it cannot take focus before.
  useEffect(
    () => () => {
      if (opener instanceof HTMLElement) opener.focus()
    },
    [opener],
  )

  return (
    <dialog
      ref={ref}
      className="modal-overlay"
      aria-label={label}
      onCancel={(e) => {
        // The caller decides, by no longer rendering it.
        e.preventDefault()
        onClose()
      }}
      onMouseDown={(e) => {
        pressedOutside.current = e.target === e.currentTarget
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget && pressedOutside.current) onClose()
      }}
    >
      <div className="modal-box" style={{ width }}>
        {children}
      </div>
    </dialog>
  )
}

export function ConfirmDialog({
  title,
  body,
  confirmLabel,
  danger = true,
  busy = false,
  error,
  onConfirm,
  onCancel,
}: {
  title: string
  body: ReactNode
  confirmLabel: string
  danger?: boolean
  busy?: boolean
  /** Why confirming failed. The dialog stays open, so this is where it is said. */
  error?: unknown
  onConfirm: () => void
  onCancel: () => void
}) {
  return (
    <Modal label={title} onClose={onCancel}>
      <div className="display" style={{ fontSize: 19, fontWeight: 600 }}>
        {title}
      </div>
      <div style={{ fontSize: 13.5, color: 'var(--text-3)', lineHeight: 1.55, margin: '10px 0 22px' }}>
        {body}
        {error != null && (
          <div style={{ marginTop: 12 }}>
            <ErrorNote error={error} />
          </div>
        )}
      </div>
      <div style={{ display: 'flex', gap: 10 }}>
        <button className="btn-ghost" style={{ flex: 1, justifyContent: 'center' }} onClick={onCancel}>
          {t('Cancel')}
        </button>
        <button
          className={danger ? 'btn-danger-outline' : 'btn-accent'}
          style={{ flex: 1, justifyContent: 'center' }}
          disabled={busy}
          onClick={onConfirm}
        >
          {busy ? t('Working…') : confirmLabel}
        </button>
      </div>
    </Modal>
  )
}

/** 1-3 importance dots used on notes. */
export function ImportanceDots({ value, color }: { value: number; color: string }) {
  return (
    <span style={{ display: 'inline-flex', gap: 3 }}>
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          style={{
            width: 6,
            height: 6,
            borderRadius: '50%',
            background: i < value ? color : 'var(--track)',
          }}
        />
      ))}
    </span>
  )
}
