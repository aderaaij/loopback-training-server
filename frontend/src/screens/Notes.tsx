import {
  Brain,
  ChatCircle,
  Eye,
  GitBranch,
  Heart,
  House,
  LockSimple,
  PencilSimple,
  Timer,
  Trash,
  WarningOctagon,
} from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { useMemo, useState } from 'react'
import { usePageHeader } from '../components/PageHeader'
import {
  ConfirmDialog,
  EmptyState,
  ErrorNote,
  ImportanceDots,
  Loading,
  Modal,
} from '../components/ui'
import { NOTE_KINDS, noteKindLabel, noteKindPlural, statusLabel } from '../lib/activity'
import { dayKeyOf, fmtDay, fmtDayYear } from '../lib/format'
import { t, tn } from '../lib/language'
import { useDeleteNote, useNoteContext, usePlanNotes, useUpdateNote } from '../lib/queries'
import type { NoteKind, PlanNote } from '../lib/types'
import '../styles/notes.css'

const KIND_ICONS: Record<string, Icon> = {
  decision: GitBranch,
  preference: Heart,
  constraint: LockSimple,
  life_context: House,
  observation: Eye,
  blocker: WarningOctagon,
}

function isExpired(n: PlanNote): boolean {
  return n.expiresAt != null && new Date(n.expiresAt).getTime() < Date.now()
}

function NoteEditModal({ note, onClose }: { note: PlanNote; onClose: () => void }) {
  const update = useUpdateNote()
  const [kind, setKind] = useState<NoteKind>(note.kind)
  const [importance, setImportance] = useState(note.importance)
  const [summary, setSummary] = useState(note.summary)
  const [body, setBody] = useState(note.body ?? '')
  const [expiresAt, setExpiresAt] = useState(note.expiresAt ? dayKeyOf(note.expiresAt) : '')

  const save = () => {
    update.mutate(
      {
        id: note.id,
        patch: {
          kind,
          importance,
          summary: summary.trim(),
          body: body.trim() || null,
          expiresAt: expiresAt ? new Date(`${expiresAt}T23:59:59`).toISOString() : null,
        },
      },
      { onSuccess: onClose },
    )
  }

  return (
    <Modal label={t('Edit note')} onClose={onClose} width={460}>
      <div className="display" style={{ fontSize: 19, fontWeight: 600 }}>
        {t('Edit note')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px' }}>
        {t('Correcting the coach’s memory is a first-class action — the LLM reads this back.')}
      </div>

      <div className="field-label">{t('Kind')}</div>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}>
        {(Object.keys(NOTE_KINDS) as NoteKind[]).map((k) => (
          <button
            key={k}
            className={`filter-chip${kind === k ? ' on' : ''}`}
            aria-pressed={kind === k}
            style={{ ['--chip-color' as string]: NOTE_KINDS[k].color, padding: '6px 11px', fontSize: 12 }}
            onClick={() => setKind(k)}
          >
            {noteKindLabel(k)}
          </button>
        ))}
      </div>

      <label className="field-label" htmlFor="summary">{tn('Summary · {n} left', 'Summary · {n} left', 280 - summary.length)}</label>
      <textarea
        id="summary"
        className="field-input"
        style={{ marginBottom: 14, resize: 'vertical', minHeight: 60 }}
        maxLength={280}
        value={summary}
        onChange={(e) => setSummary(e.target.value)}
      />

      <label className="field-label" htmlFor="body">{t('Body (optional)')}</label>
      <textarea
        id="body"
        className="field-input"
        style={{ marginBottom: 14, resize: 'vertical', minHeight: 80 }}
        value={body}
        onChange={(e) => setBody(e.target.value)}
      />

      <div style={{ display: 'flex', gap: 12, marginBottom: 22 }}>
        <div style={{ flex: 1 }}>
          <div className="field-label">{t('Importance')}</div>
          <div style={{ display: 'flex', gap: 6 }}>
            {[1, 2, 3].map((v) => (
              <button
                key={v}
                className={`filter-chip${importance === v ? ' on' : ''}`}
                aria-pressed={importance === v}
                style={{ flex: 1, textAlign: 'center', justifyContent: 'center' }}
                onClick={() => setImportance(v)}
              >
                {v}
              </button>
            ))}
          </div>
        </div>
        <div style={{ flex: 1 }}>
          <label className="field-label" htmlFor="expires">{t('Expires (optional)')}</label>
          <input
            id="expires"
            type="date"
            className="field-input"
            value={expiresAt}
            onChange={(e) => setExpiresAt(e.target.value)}
          />
        </div>
      </div>

      {update.error && (
        <div style={{ marginBottom: 12 }}>
          <ErrorNote error={update.error} />
        </div>
      )}

      <div style={{ display: 'flex', gap: 10 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {t('Cancel')}
        </button>
        <button
          className="btn-accent"
          style={{ flex: 1 }}
          disabled={update.isPending || summary.trim().length === 0}
          onClick={save}
        >
          {update.isPending ? t('Saving…') : t('Save')}
        </button>
      </div>
    </Modal>
  )
}

function CoachPanel() {
  const { data, error } = useNoteContext()
  if (!data) {
    return (
      <div className="coach-panel">
        {error ? <ErrorNote error={error} /> : <Loading label={t('Loading context…')} />}
      </div>
    )
  }
  const fresh = data.last_note_age_days != null && data.last_note_age_days < 7

  return (
    <div className="coach-panel">
      <span className="cp-glow" />
      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <Brain size={22} weight="bold" color="var(--accent)" />
        <div>
          <div className="cp-title">{t('What your coach sees')}</div>
          <div className="cp-endpoint">GET /api/plan-notes/context</div>
        </div>
      </div>

      <div className={`cp-banner ${fresh ? 'fresh' : 'stale'}`}>
        <span
          className="dot"
          style={{
            background: fresh ? 'var(--green)' : 'var(--amber)',
            boxShadow: `0 0 7px color-mix(in srgb, ${fresh ? 'var(--green)' : 'var(--amber)'} calc(100% * var(--glow)), transparent)`,
          }}
        />
        <span className="text" style={{ color: `color-mix(in srgb, ${fresh ? 'var(--green) 40%' : 'var(--amber) 35%'}, var(--text))` }}>
          {data.continuity_hint}
        </span>
      </div>

      <div className="mono-label" style={{ marginBottom: 8 }}>
        {t('Resolved active plan')}
      </div>
      <div className="cp-plan">
        {data.plan ? (
          <>
            <div className="display" style={{ fontSize: 14, fontWeight: 600 }}>
              {data.plan.name}
            </div>
            <div style={{ fontSize: 11.5, color: 'var(--muted)', marginTop: 3 }}>
              {fmtDay(data.plan.start_date)} — {data.plan.end_date ? fmtDay(data.plan.end_date) : t('open')} ·{' '}
              {statusLabel(data.plan.status)}
            </div>
          </>
        ) : (
          <div style={{ fontSize: 12.5, color: 'var(--muted)' }}>{t('No active plan resolved.')}</div>
        )}
      </div>

      <div className="mono-label" style={{ marginBottom: 10 }}>
        {t('Ranked notes fed to LLM')}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {data.notes.length === 0 && (
          <div style={{ fontSize: 12.5, color: 'var(--muted)' }}>{t('No notes in the context window.')}</div>
        )}
        {data.notes.slice(0, 8).map((n) => {
          const k = NOTE_KINDS[n.kind]
          return (
            <div className="cp-note" key={n.id} style={{ borderLeftColor: k?.color ?? 'var(--accent)' }}>
              <span className="k" style={{ color: k?.color ?? 'var(--accent)' }}>
                {noteKindLabel(n.kind)}
              </span>
              <span className="t">{n.summary}</span>
            </div>
          )
        })}
      </div>

      <div style={{ fontSize: 11, color: 'var(--faint)', lineHeight: 1.5, marginTop: 16 }}>
        {t('Expired & low-importance notes are omitted. Edit or delete any note to correct what the coach remembers.')}
      </div>
    </div>
  )
}

export function Notes() {
  const [kindFilter, setKindFilter] = useState<string | undefined>(undefined)
  const { data: notes, isLoading, error } = usePlanNotes({ kind: kindFilter, includeExpired: true })
  const deleteNote = useDeleteNote()
  const [editing, setEditing] = useState<PlanNote | null>(null)
  const [deleting, setDeleting] = useState<PlanNote | null>(null)

  const activeCount = useMemo(() => (notes ?? []).filter((n) => !isExpired(n)).length, [notes])
  usePageHeader(
    t('Coach notes'),
    notes
      ? tn('{n} active · what your coach remembers', '{n} active · what your coach remembers', activeCount)
      : undefined,
  )

  return (
    <div className="screen">
      <div className="notes-grid">
        <div>
          <div className="note-filters">
            <button
              className={`filter-chip${kindFilter === undefined ? ' on' : ''}`}
              aria-pressed={kindFilter === undefined}
              onClick={() => setKindFilter(undefined)}
            >
              {t('All', undefined, 'notes')}
            </button>
            {Object.entries(NOTE_KINDS).map(([k, meta]) => (
              <button
                key={k}
                className={`filter-chip${kindFilter === k ? ' on' : ''}`}
                aria-pressed={kindFilter === k}
                style={{ ['--chip-color' as string]: meta.color }}
                onClick={() => setKindFilter(k)}
              >
                {noteKindPlural(k)}
              </button>
            ))}
          </div>

          {error && <ErrorNote error={error} />}
          {isLoading && <Loading label={t('Loading notes…')} />}

          {!isLoading && (notes ?? []).length === 0 && !error && (
            <div className="card">
              <EmptyState icon={Brain} title={t('No notes yet')}>
                {t(
                  'As you talk to your LLM coach it distils decisions, preferences, constraints and observations into notes here — its memory between conversations.',
                )}
              </EmptyState>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {(notes ?? []).map((n) => {
              const k = NOTE_KINDS[n.kind]
              const KindIcon = KIND_ICONS[n.kind] ?? Eye
              const expired = isExpired(n)
              return (
                <div
                  className={`note-card${expired ? ' expired' : ''}`}
                  key={n.id}
                  style={{
                    borderColor: expired
                      ? 'var(--grid-line)'
                      : `color-mix(in srgb, ${k?.color ?? 'var(--accent)'} 22%, transparent)`,
                  }}
                >
                  <div className="n-head">
                    <span
                      className="note-kind"
                      style={{
                        color: k && `color-mix(in srgb, ${k.color} var(--tint-ink), var(--text))`,
                        background: `color-mix(in srgb, ${k?.color ?? 'var(--accent)'} 16%, transparent)`,
                      }}
                    >
                      <KindIcon size={12} weight="fill" />
                      {n.kind === 'life_context' ? t('life context') : noteKindLabel(n.kind)}
                    </span>
                    <ImportanceDots value={n.importance} color={k?.color ?? 'var(--accent)'} />
                    {expired && <span className="note-expired-tag">{t('Expired')}</span>}
                    <span className="n-actions">
                      <button title={t('Edit')} onClick={() => setEditing(n)}>
                        <PencilSimple size={15} />
                      </button>
                      <button title={t('Delete')} onClick={() => setDeleting(n)}>
                        <Trash size={15} />
                      </button>
                    </span>
                  </div>
                  <div className="n-summary">{n.summary}</div>
                  {n.body && <div className="n-body">{n.body}</div>}
                  <div className="n-foot">
                    <span>{fmtDayYear(n.created_at)}</span>
                    {n.conversationId && (
                      <span className="f-item">
                        <ChatCircle size={12} />
                        {n.conversationId.slice(0, 8)}
                      </span>
                    )}
                    {n.expiresAt && (
                      <span className="f-item" style={{ color: 'var(--muted)' }}>
                        <Timer size={12} />
                        {expired
                          ? t('expired {date}', { date: fmtDay(n.expiresAt) })
                          : t('expires {date}', { date: fmtDay(n.expiresAt) })}
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        <CoachPanel />
      </div>

      {editing && <NoteEditModal note={editing} onClose={() => setEditing(null)} />}
      {deleting && (
        <ConfirmDialog
          title={t('Delete this note?')}
          body={
            <>
              “{deleting.summary}”
              <br />
              {t('The coach will no longer see it in any future conversation.')}
            </>
          }
          confirmLabel={t('Delete')}
          busy={deleteNote.isPending}
          error={deleteNote.error}
          onCancel={() => {
            deleteNote.reset()
            setDeleting(null)
          }}
          onConfirm={() =>
            deleteNote.mutate(deleting.id, {
              onSuccess: () => setDeleting(null),
            })
          }
        />
      )}
    </div>
  )
}
