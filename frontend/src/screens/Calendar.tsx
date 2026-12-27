import { CaretLeft, CaretRight, Check, type Icon, Warning, X } from '@phosphor-icons/react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { usePageHeader } from '../components/PageHeader'
import { ConflictPill, ErrorNote, Loading, SectionLabel, StatusPill } from '../components/ui'
import { addDays, fmtMonthYear, startOfWeek, toDateKey, todayKey, weekdayName } from '../lib/format'
import { entryLink } from '../lib/calendarLink'
import { entryStatus, type EntryStatus } from '../lib/calendarStatus'
import { t } from '../lib/language'
import { useCalendar } from '../lib/queries'
import type { CalendarEntry } from '../lib/types'
import { useWeekStart } from '../lib/weekStart'
import '../styles/screens.css'

function eventStyle(e: CalendarEntry): { bg: string; col: string } {
  if (e.kind === 'run') {
    return { bg: 'color-mix(in srgb, var(--accent) 18%, transparent)', col: 'var(--accent-ink)' }
  }
  return { bg: 'color-mix(in srgb, var(--purple) 16%, transparent)', col: 'var(--purple-ink)' }
}

/**
 * How each status is marked on a calendar chip, in one place. Typed by
 * `EntryStatus`, so adding a status fails to compile until it's listed here.
 * Skipped has no icon (its strikethrough says it) but screen readers still
 * hear the label. The same goes for an optional run that was left out, which
 * is only dimmed.
 */
const STATUS_MARK: Record<EntryStatus, { icon: Icon | null; srOnly: boolean }> = {
  completed: { icon: Check, srOnly: false },
  missed: { icon: X, srOnly: false },
  skipped: { icon: null, srOnly: true },
  optional: { icon: null, srOnly: true },
  upcoming: { icon: null, srOnly: false },
}

/** A status in words. Spelled out so each one is a text `t()` can find. */
function markLabel(status: EntryStatus): string {
  switch (status) {
    case 'completed':
      return t('Completed')
    case 'missed':
      return t('Missed')
    case 'skipped':
      return t('Skipped')
    case 'optional':
      return t('Optional')
    case 'upcoming':
      return t('Upcoming')
  }
}

function StatusMark({ status }: { status: EntryStatus }) {
  const { icon: MarkIcon, srOnly } = STATUS_MARK[status]
  const label = markLabel(status)
  if (MarkIcon) return <MarkIcon className="cal-mark" size={10} weight="bold" role="img" aria-label={label} />
  if (srOnly) return <span className="cal-sr">{label}: </span>
  return null
}

export function Calendar() {
  usePageHeader(t('Calendar'), t('runs from the watch queue · strength from plan schedules'))

  const [view, setView] = useState<'month' | 'week'>('month')
  const [anchor, setAnchor] = useState(() => new Date())
  const weekStart = useWeekStart()

  // Visible range: month grid (starts on the athlete's week start, 6 rows max) or single week.
  const range = useMemo(() => {
    if (view === 'week') {
      const start = startOfWeek(anchor, weekStart)
      return { start, end: addDays(start, 6) }
    }
    const first = new Date(anchor.getFullYear(), anchor.getMonth(), 1)
    const gridStart = startOfWeek(first, weekStart)
    const last = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0)
    const gridEnd = addDays(startOfWeek(last, weekStart), 6)
    return { start: gridStart, end: gridEnd }
  }, [view, anchor, weekStart])

  const { data, isLoading, error } = useCalendar(toDateKey(range.start), toDateKey(range.end))

  const byDate = useMemo(() => {
    const map = new Map<string, CalendarEntry[]>()
    for (const e of data?.entries ?? []) {
      const list = map.get(e.date) ?? []
      list.push(e)
      map.set(e.date, list)
    }
    return map
  }, [data])

  const cells = useMemo(() => {
    const out: { date: Date; key: string; muted: boolean }[] = []
    for (let d = new Date(range.start); d <= range.end; d = addDays(d, 1)) {
      out.push({ date: d, key: toDateKey(d), muted: d.getMonth() !== anchor.getMonth() })
    }
    return out
  }, [range, anchor])

  const weekDays = useMemo(() => {
    const start = startOfWeek(view === 'week' ? anchor : new Date(), weekStart)
    return Array.from({ length: 7 }, (_, i) => {
      const date = addDays(start, i)
      return { date, key: toDateKey(date) }
    })
  }, [view, anchor, weekStart])

  const step = (dir: 1 | -1) => {
    setAnchor((a) =>
      view === 'month' ? new Date(a.getFullYear(), a.getMonth() + dir, 1) : addDays(a, dir * 7),
    )
  }

  const today = todayKey()
  const conflictLabel = t('Run and strength session on the same day')

  return (
    <div className="screen">
      <div className="cal-toolbar">
        <div className="seg-toggle">
          <button className={view === 'month' ? 'on' : ''} aria-pressed={view === 'month'} onClick={() => setView('month')}>
            {t('Month')}
          </button>
          <button className={view === 'week' ? 'on' : ''} aria-pressed={view === 'week'} onClick={() => setView('week')}>
            {t('Week')}
          </button>
        </div>
        <div className="cal-legend">
          <span className="lg">
            <span className="swatch" style={{ background: 'var(--accent)' }} />
            {t('Run')}
          </span>
          <span className="lg">
            <span className="swatch" style={{ background: 'var(--purple)' }} />
            {t('Strength')}
          </span>
          <span className="lg">
            <Warning className="cal-conflict-icon" size={12} weight="fill" aria-hidden />
            {t('Conflict')}
          </span>
        </div>
      </div>

      {error && <ErrorNote error={error} />}
      {isLoading && <Loading label={t('Loading schedule…')} />}

      {view === 'month' && !isLoading && (
        <div className="cal-month-card">
          <div className="cal-month-head">
            <span className="month-name">{fmtMonthYear(anchor)}</span>
            <div className="month-btns">
              <button aria-label={t('Previous month')} onClick={() => step(-1)}>
                <CaretLeft size={14} weight="bold" />
              </button>
              <button aria-label={t('Next month')} onClick={() => step(1)}>
                <CaretRight size={14} weight="bold" />
              </button>
            </div>
          </div>
          <div className="cal-dow-row">
            {cells.slice(0, 7).map((c) => (
              <span key={c.key}>{weekdayName(c.date, 'narrow')}</span>
            ))}
          </div>
          <div className="cal-grid">
            {cells.map((c) => {
              const events = byDate.get(c.key) ?? []
              const conflict = events.some((e) => e.conflict)
              const cls = [
                'cal-cell',
                c.muted ? 'muted' : '',
                c.key === today ? 'today' : '',
              ]
                .filter(Boolean)
                .join(' ')
              return (
                <div className={cls} key={c.key}>
                  <span className="cell-head">
                    <span className="cell-day">{c.date.getDate()}</span>
                    {conflict && (
                      <span
                        className="cal-conflict-icon"
                        role="img"
                        aria-label={conflictLabel}
                        title={conflictLabel}
                      >
                        <Warning size={12} weight="fill" aria-hidden />
                      </span>
                    )}
                  </span>
                  <div className="cell-events">
                    {events.slice(0, 3).map((e, i) => {
                      const st = eventStyle(e)
                      const status = entryStatus(e, today)
                      const to = entryLink(e)
                      const attrs = {
                        className: `cal-event ${status}`,
                        style: { background: st.bg, color: st.col },
                        title:
                          status !== 'upcoming'
                            ? `${e.title} · ${markLabel(status)}`
                            : e.optional
                              ? `${e.title} · ${t('Optional')}`
                              : e.title,
                      }
                      const label = (
                        <>
                          <StatusMark status={status} />
                          {e.title}
                        </>
                      )
                      return to ? (
                        <Link key={i} to={to} {...attrs}>
                          {label}
                        </Link>
                      ) : (
                        <span key={i} {...attrs}>
                          {label}
                        </span>
                      )
                    })}
                    {events.length > 3 && (
                      <span className="mono-meta" style={{ fontSize: 9 }}>
                        {t('+{n} more', { n: events.length - 3 })}
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {view === 'week' && !isLoading && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 14 }}>
          <div className="month-btns" style={{ display: 'flex', gap: 8 }}>
            <button className="btn-ghost" style={{ padding: '7px 12px' }} onClick={() => step(-1)}>
              <CaretLeft size={13} weight="bold" /> {t('Prev')}
            </button>
            <button className="btn-ghost" style={{ padding: '7px 12px' }} onClick={() => step(1)}>
              {t('Next')} <CaretRight size={13} weight="bold" />
            </button>
          </div>
        </div>
      )}

      {!isLoading && (
        <div className="card" style={{ overflow: 'hidden' }}>
          <div style={{ padding: '16px 20px 12px' }}>
            <SectionLabel>{view === 'week' ? t('Week') : t('This week')}</SectionLabel>
          </div>
          {weekDays.map(({ date, key }) => {
            const dow = weekdayName(date, 'short')
            const events = byDate.get(key) ?? []
            const isToday = key === today
            if (events.length === 0) {
              return (
                <div className="week-row" key={key} style={{ cursor: 'default' }}>
                  <div className="wr-date">
                    <div className="wr-dow">{dow}</div>
                    <div className="wr-day" style={{ color: isToday ? 'var(--accent)' : 'var(--disabled)' }}>
                      {date.getDate()}
                    </div>
                  </div>
                  <span className="wr-bar" style={{ background: 'var(--track)' }} />
                  <div style={{ flex: 1 }}>
                    <div className="row-title" style={{ color: 'var(--faint)' }}>
                      {t('Rest')}
                    </div>
                    <div className="row-meta">{t('recovery day')}</div>
                  </div>
                </div>
              )
            }
            return events.map((e, j) => {
              const st = eventStyle(e)
              const status = entryStatus(e, today)
              const to = entryLink(e)
              const row = (
                <>
                  <div className="wr-date" style={{ visibility: j === 0 ? 'visible' : 'hidden' }}>
                    <div className="wr-dow">{dow}</div>
                    <div className="wr-day" style={{ color: isToday ? 'var(--accent)' : 'var(--text)' }}>
                      {date.getDate()}
                    </div>
                  </div>
                  <span className="wr-bar" style={{ background: st.col }} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div className={`row-title${status === 'skipped' ? ' cal-skipped' : ''}`}>{e.title}</div>
                    <div className="row-meta">
                      {e.kind === 'strength'
                        ? [e.planName, e.routineId ? t('routine') : null].filter(Boolean).join(' · ') || t('strength')
                        : e.planName || t('watch queue')}
                    </div>
                  </div>
                  {e.conflict && <ConflictPill />}
                  {e.optional && status === 'upcoming' && <StatusPill status="optional" />}
                  <StatusPill status={status === 'upcoming' ? (e.status ?? 'planned') : status} />
                </>
              )
              return to ? (
                <Link className="week-row link" to={to} key={`${key}-${j}`}>
                  {row}
                </Link>
              ) : (
                <div className="week-row" key={`${key}-${j}`} style={{ cursor: 'default' }}>
                  {row}
                </div>
              )
            })
          })}
        </div>
      )}
    </div>
  )
}
