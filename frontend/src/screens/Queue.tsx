import { CheckCircle, Trash, Watch, WarningCircle } from '@phosphor-icons/react'
import { useEffect, useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { usePageHeader } from '../components/PageHeader'
import {
  ConfirmDialog,
  EmptyState,
  ErrorNote,
  IconTile,
  Loading,
  SectionLabel,
  StatusPill,
} from '../components/ui'
import { activityMeta, missedReasonLabel } from '../lib/activity'
import {
  distanceShortUnit,
  distanceValue,
  fmtDay,
  fmtDowDayTime,
  fmtDuration,
  fmtNumber,
  goalMeters,
} from '../lib/format'
import { t, tn } from '../lib/language'
import {
  useAcknowledgeFeedback,
  useDeleteQueueItem,
  useFeedback,
  usePlans,
  useQueue,
} from '../lib/queries'
import { type Units, useUnits } from '../lib/units'
import type { CompositionStep, QueueItem, WorkoutComposition } from '../lib/types'
import '../styles/queue.css'

/** A step's purpose as the coach set it, in words; one this list lacks shows as sent, capitalised. */
function purposeLabel(purpose: string): string {
  switch (purpose) {
    case 'warmup':
      return t('Warm-up')
    case 'work':
      return t('Work')
    case 'rest':
      return t('Rest')
    case 'cooldown':
      return t('Cooldown')
    default:
      return purpose.charAt(0).toUpperCase() + purpose.slice(1)
  }
}

function stepsOf(comp: WorkoutComposition, units: Units): { label: string; flex: number }[] {
  const out: { label: string; flex: number }[] = []
  const secondsOf = (s: CompositionStep | undefined) => {
    const g = s?.goal
    if (!g?.value) return 60
    if (g.type === 'time') return g.unit === 'minutes' ? g.value * 60 : g.value
    return 300 // distance goals get a nominal width
  }
  const nameOf = (s: CompositionStep | undefined, fallback: string) => (s?.purpose ? purposeLabel(s.purpose) : fallback)
  const labelWithGoal = (s: CompositionStep | undefined, fallback: string) => {
    const g = s?.goal
    const name = nameOf(s, fallback)
    if (g?.type === 'time' && g.value) {
      return `${name} ${fmtDuration(g.unit === 'minutes' ? g.value * 60 : g.value)}`
    }
    if (g?.type === 'distance' && g.value) {
      const dist = distanceValue(goalMeters(g.value, g.unit), units)
      return `${name} ${fmtNumber(dist, dist < 10 ? 1 : 0)}${distanceShortUnit(units)}`
    }
    return name
  }
  if (comp.warmup) out.push({ label: labelWithGoal(comp.warmup, t('Warm-up')), flex: secondsOf(comp.warmup) })
  for (const b of comp.blocks ?? []) {
    for (const s of b.steps ?? []) {
      const iter = b.iterations ?? 1
      out.push({
        label: `${iter > 1 ? `${iter}× ` : ''}${labelWithGoal(s, t('Work'))}`,
        flex: secondsOf(s) * iter,
      })
    }
  }
  if (comp.cooldown) out.push({ label: labelWithGoal(comp.cooldown, t('Cooldown')), flex: secondsOf(comp.cooldown) })
  return out
}

export function Queue() {
  const units = useUnits()
  const { data: queue, isLoading, error } = useQueue(undefined, 200)
  const { data: feedback, error: feedbackError } = useFeedback()
  const { data: plans } = usePlans()
  const ack = useAcknowledgeFeedback()
  const del = useDeleteQueueItem()
  const [deleting, setDeleting] = useState<QueueItem | null>(null)

  // The calendar links here as /queue#<item id>: highlight that item and
  // scroll it into view once the list has loaded.
  const targetId = useLocation().hash.slice(1)
  const targetLoaded = !!targetId && (queue ?? []).some((q) => q.id === targetId)
  useEffect(() => {
    if (targetLoaded) document.getElementById(`queue-${targetId}`)?.scrollIntoView({ block: 'center' })
  }, [targetId, targetLoaded])

  const planName = useMemo(() => {
    const map = new Map<string, string>()
    for (const p of plans ?? []) map.set(p.id, p.name)
    return map
  }, [plans])

  const pendingCount = (queue ?? []).filter((q) => q.status === 'pending').length
  usePageHeader(
    t('Watch queue'),
    queue
      ? [
          tn('{n} item', '{n} items', queue.length),
          tn('{n} pending', '{n} pending', pendingCount),
          t('{n} feedback', { n: feedback?.length ?? 0 }),
        ].join(' · ')
      : undefined,
  )

  return (
    <div className="screen">
      <div className="queue-grid">
        <div>
          <div style={{ marginBottom: 13 }}>
            <SectionLabel>{t('Watch queue')}</SectionLabel>
          </div>

          {error && <ErrorNote error={error} />}
          {isLoading && <Loading label={t('Loading queue…')} />}

          {!isLoading && (queue ?? []).length === 0 && !error && (
            <div className="card">
              <EmptyState icon={Watch} title={t('Queue is empty')}>
                {t(
                  'Your LLM coach queues structured workouts here; the iOS app syncs them to the Apple Watch. Nothing is waiting right now.',
                )}
              </EmptyState>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {(queue ?? []).map((q) => {
              const meta = activityMeta(q.activity_type)
              const steps = q.workout_data ? stepsOf(q.workout_data, units) : []
              const metaParts = [
                q.scheduled_date ? fmtDowDayTime(q.scheduled_date) : t('unscheduled'),
                q.plan_id ? planName.get(q.plan_id) : null,
              ].filter(Boolean)
              return (
                <div className={`queue-card${q.id === targetId ? ' target' : ''}`} id={`queue-${q.id}`} key={q.id}>
                  <div className="q-top">
                    <IconTile icon={meta.icon} color={meta.color} size={40} iconSize={20} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className="q-title">{q.title}</div>
                      <div className="q-meta">{metaParts.join(' · ')}</div>
                    </div>
                    {q.optional && <StatusPill status="optional" />}
                    <StatusPill status={q.status} />
                    <button className="q-del" title={t('Delete queue item')} onClick={() => setDeleting(q)}>
                      <Trash size={16} />
                    </button>
                  </div>
                  {steps.length > 0 && (
                    <div className="q-steps">
                      {steps.slice(0, 6).map((s, i) => (
                        <div className="q-step" key={i} style={{ flex: s.flex }}>
                          <div className="st-label">{s.label}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        <div>
          <div style={{ marginBottom: 13 }}>
            <SectionLabel>{t('Missed-workout feedback')}</SectionLabel>
          </div>

          {feedbackError && <ErrorNote error={feedbackError} />}
          {feedback?.length === 0 && (
            <div className="card">
              <EmptyState icon={CheckCircle} title={t('No missed workouts')}>
                {t('When a scheduled session is missed, the iOS app records why — those show up here for review.')}
              </EmptyState>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {(feedback ?? []).map((f) => {
              const acked = f.acknowledgedAt != null
              const actionLabel =
                f.action === 'move' && f.newDate
                  ? t('Rescheduled → {date}', { date: fmtDay(f.newDate) })
                  : f.action === 'move'
                    ? t('Rescheduled')
                    : f.action === 'skip'
                      ? t('Skipped')
                      : t('Adjusted')
              return (
                <div className={`fb-card${acked ? ' done' : ''}`} key={f.id}>
                  <div className="fb-top">
                    <WarningCircle size={26} weight="fill" color="var(--amber)" style={{ flexShrink: 0 }} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className="fb-title">{f.workoutName}</div>
                      <div className="fb-date">{fmtDowDayTime(f.scheduledDate)}</div>
                    </div>
                  </div>
                  <div className="fb-facts">
                    <span style={{ color: 'var(--muted)' }}>{t('Reason')}</span>
                    <span style={{ fontWeight: 600 }}>{missedReasonLabel(f.reason)}</span>
                    <span style={{ color: 'var(--faint)' }}>·</span>
                    <span style={{ color: 'var(--muted)' }}>{t('Action')}</span>
                    <span style={{ fontWeight: 600, color: 'var(--accent)' }}>{actionLabel}</span>
                  </div>
                  {f.reasonNote && (
                    <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 8, lineHeight: 1.5 }}>
                      “{f.reasonNote}”
                    </div>
                  )}
                  {acked ? (
                    <div className="fb-acked">
                      <CheckCircle size={16} weight="bold" />
                      {t('Acknowledged')}
                    </div>
                  ) : (
                    <button className="fb-ack" disabled={ack.isPending} onClick={() => ack.mutate(f)}>
                      {ack.isPending && ack.variables.id === f.id ? t('Saving…') : t('Acknowledge')}
                    </button>
                  )}
                  {ack.error && ack.variables.id === f.id && (
                    <div style={{ marginTop: 10 }}>
                      <ErrorNote error={ack.error} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {deleting && (
        <ConfirmDialog
          title={t('Delete this queue item?')}
          body={
            deleting.status === 'pending'
              ? t('“{title}” will be removed from the watch queue. The watch will never receive it.', {
                  title: deleting.title,
                })
              : t('“{title}” will be removed from the watch queue.', { title: deleting.title })
          }
          confirmLabel={t('Delete')}
          busy={del.isPending}
          error={del.error}
          onCancel={() => {
            del.reset()
            setDeleting(null)
          }}
          onConfirm={() =>
            del.mutate(deleting.id, {
              onSuccess: () => setDeleting(null),
            })
          }
        />
      )}
    </div>
  )
}
