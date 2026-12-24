import {
  Archive,
  Database,
  EnvelopeSimple,
  Key,
  Prohibit,
  ShieldCheck,
  ShieldWarning,
  SignIn,
  UserCircleMinus,
  UserCirclePlus,
  UserMinus,
  UserPlus,
} from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { Navigate } from 'react-router-dom'
import { usePageHeader } from '../components/PageHeader'
import { ErrorNote, Loading, SectionLabel } from '../components/ui'
import { useAuth } from '../lib/auth'
import { fmtBytes, fmtNumber, relTime } from '../lib/format'
import { t, tn } from '../lib/language'
import { useAuthEvents, useBackupNow, useSystemStatus } from '../lib/queries'
import type { AuthEventRow } from '../lib/types'
import '../styles/settings.css'
import '../styles/system.css'

const str = (v: unknown): string | null => (typeof v === 'string' && v ? v : null)

function eventView(e: AuthEventRow): { icon: Icon; text: string; tone: 'ok' | 'warn' | 'bad' } {
  const who = e.username ?? t('unknown')
  const actor = e.actorUsername ?? t('admin')
  const byOther = e.actorUsername != null && e.actorUsername !== e.username
  const tokenName = str(e.detail?.name)
  const device = str(e.detail?.device)
  const isAdminAccount = str(e.detail?.role) === 'admin'
  switch (e.event) {
    case 'login_success':
      // A phone that scanned the QR code under Settings signs in without a password.
      if (str(e.detail?.method) === 'pairing') {
        return {
          icon: SignIn,
          text: device
            ? t('{who} connected a phone with a QR code ({device})', { who, device })
            : t('{who} connected a phone with a QR code', { who }),
          tone: 'ok',
        }
      }
      return {
        icon: SignIn,
        text: device ? t('{who} signed in ({device})', { who, device }) : t('{who} signed in', { who }),
        tone: 'ok',
      }
    case 'pairing_failed':
      return {
        icon: ShieldWarning,
        text: t('A QR code for the phone app was refused (expired, used or unknown)'),
        tone: 'bad',
      }
    case 'login_failed':
      return { icon: ShieldWarning, text: t('Failed login for “{who}”', { who }), tone: 'bad' }
    case 'login_rate_limited': {
      // Since the event carries the path, it says which limit: older rows are all "login".
      const path = str(e.detail?.path)
      const text =
        path == null || path.endsWith('/auth/login')
          ? t('Login rate limit tripped')
          : path.endsWith('/pairing/redeem')
            ? t('Phone QR code rate limit tripped')
            : path.includes('/auth/invite/')
              ? t('Invitation link rate limit tripped')
              : path.startsWith('/oauth/')
                ? t('Assistant sign-in rate limit tripped')
                : path.includes('/me/export')
                  ? t('Data download rate limit tripped')
                  : t('Sign-in rate limit tripped')
      return { icon: Prohibit, text, tone: 'bad' }
    }
    case 'password_changed':
      return { icon: Key, text: t('{who} changed their password', { who }), tone: 'ok' }
    case 'password_reset':
      return { icon: Key, text: t("{actor} reset {who}'s password", { actor, who }), tone: 'warn' }
    case 'token_created':
      return {
        icon: Key,
        text: tokenName ? t('{who} created token “{name}”', { who, name: tokenName }) : t('{who} created token', { who }),
        tone: 'ok',
      }
    case 'token_revoked':
      return {
        icon: Key,
        text: byOther
          ? tokenName
            ? t("{actor} revoked {who}'s token “{name}”", { actor, who, name: tokenName })
            : t("{actor} revoked {who}'s token", { actor, who })
          : tokenName
            ? t('{who} revoked token “{name}”', { who, name: tokenName })
            : t('{who} revoked token', { who }),
        tone: 'warn',
      }
    case 'user_created':
      // Someone who opened an invitation link made the account themselves.
      if (str(e.detail?.method) === 'invite') {
        return { icon: UserPlus, text: t('{who} joined with an invitation from {actor}', { who, actor }), tone: 'ok' }
      }
      return {
        icon: UserPlus,
        text: isAdminAccount
          ? t('{actor} created account {who} (admin)', { actor, who })
          : t('{actor} created account {who}', { actor, who }),
        tone: 'ok',
      }
    case 'invite_created': {
      const invited = str(e.detail?.for)
      return {
        icon: EnvelopeSimple,
        text: invited
          ? t('{actor} made an invitation link for {name}', { actor, name: invited })
          : t('{actor} made an invitation link', { actor }),
        tone: 'ok',
      }
    }
    case 'invite_withdrawn': {
      const invited = str(e.detail?.for)
      return {
        icon: EnvelopeSimple,
        text: invited
          ? t('{actor} withdrew an invitation for {name}', { actor, name: invited })
          : t('{actor} withdrew an invitation', { actor }),
        tone: 'warn',
      }
    }
    case 'invite_failed':
      // Most often someone opening the link they already used, to get back
      // to the dashboard: worth seeing, not an alarm.
      return {
        icon: ShieldWarning,
        text: t('An invitation link was refused (used, withdrawn, expired or unknown)'),
        tone: 'warn',
      }
    case 'user_deactivated':
      return { icon: UserCircleMinus, text: t('{actor} deactivated {who}', { actor, who }), tone: 'bad' }
    case 'user_reactivated':
      return { icon: UserCirclePlus, text: t('{actor} reactivated {who}', { actor, who }), tone: 'ok' }
    case 'user_deleted': {
      // The account is gone, so the feed is the only place that says what went with it.
      const workouts = typeof e.detail?.workouts === 'number' ? e.detail.workouts : 0
      const count = fmtNumber(workouts, 0, true)
      let text: string
      if (workouts > 0) {
        text = isAdminAccount
          ? tn(
              '{actor} deleted account {who} (admin) and its {count} workout',
              '{actor} deleted account {who} (admin) and its {count} workouts',
              workouts,
              { actor, who, count },
            )
          : tn(
              '{actor} deleted account {who} and its {count} workout',
              '{actor} deleted account {who} and its {count} workouts',
              workouts,
              { actor, who, count },
            )
      } else {
        text = isAdminAccount
          ? t('{actor} deleted account {who} (admin)', { actor, who })
          : t('{actor} deleted account {who}', { actor, who })
      }
      return { icon: UserMinus, text, tone: 'bad' }
    }
    case 'user_read_only_on':
      return { icon: ShieldCheck, text: t('{actor} made {who} read-only', { actor, who }), tone: 'warn' }
    case 'user_read_only_off':
      return { icon: ShieldCheck, text: t('{actor} let {who} make changes again', { actor, who }), tone: 'warn' }
    case 'setup_completed':
      return { icon: ShieldCheck, text: t('First-run setup — admin account “{who}” created', { who }), tone: 'ok' }
    case 'token_rejected': {
      // A device still presenting a dead token. Expired/inactive resolve to a
      // user (stranded household device, warn); unknown tokens don't (bad).
      const reason = str(e.detail?.reason)
      const hint = str(e.detail?.token_hint)
      if (reason === 'scope') {
        // A coach token used for something no coach tool does: the athlete's
        // own client pointed at the wrong token, or a leaked one being tried.
        const what = [str(e.detail?.method), str(e.detail?.path)].filter(Boolean).join(' ')
        if (str(e.detail?.scope) === 'watch') {
          const text = t("{who}'s watch token “{name}” was refused outside the watch app ({what})", {
            who,
            name: tokenName ?? '',
            what,
          })
          return { icon: ShieldWarning, text, tone: 'warn' }
        }
        const text = tokenName
          ? what
            ? t("{who}'s coach token “{name}” was refused outside the coach ({what})", { who, name: tokenName, what })
            : t("{who}'s coach token “{name}” was refused outside the coach", { who, name: tokenName })
          : what
            ? t("{who}'s coach token was refused outside the coach ({what})", { who, what })
            : t("{who}'s coach token was refused outside the coach", { who })
        return { icon: ShieldWarning, text, tone: 'warn' }
      }
      if (reason === 'expired') {
        return {
          icon: Key,
          text: tokenName
            ? t("{who}'s token “{name}” rejected — expired", { who, name: tokenName })
            : t("{who}'s token rejected — expired", { who }),
          tone: 'warn',
        }
      }
      if (reason === 'inactive') {
        return {
          icon: Key,
          text: tokenName
            ? t("{who}'s token “{name}” rejected — account inactive", { who, name: tokenName })
            : t("{who}'s token rejected — account inactive", { who }),
          tone: 'warn',
        }
      }
      return {
        icon: ShieldWarning,
        text: hint ? t('Rejected unknown token (…{hint})', { hint }) : t('Rejected unknown token'),
        tone: 'bad',
      }
    }
    default:
      return { icon: ShieldWarning, text: `${e.event}${e.username != null ? ` — ${e.username}` : ''}`, tone: 'warn' }
  }
}

const TONE: Record<'ok' | 'warn' | 'bad', string> = {
  ok: 'var(--green)',
  warn: 'var(--amber)',
  bad: 'var(--red)',
}

export function System() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const system = useSystemStatus(isAdmin)
  const events = useAuthEvents(isAdmin)
  const backupNow = useBackupNow()

  usePageHeader(t('System'), t('backups · database · auth activity'))

  if (!isAdmin) return <Navigate to="/" replace />

  const s = system.data
  const backupAgeH = s?.backup ? (Date.now() - new Date(s.backup.completedAt).getTime()) / 3_600_000 : null
  // Nightly cadence: fresh under ~26h, stale under two missed nights, dead after.
  const backupTone = backupAgeH == null ? 'bad' : backupAgeH < 26 ? 'ok' : backupAgeH < 50 ? 'warn' : 'bad'

  return (
    <div className="system-wrap screen">
      {system.error != null && <ErrorNote error={system.error} />}
      {system.isLoading && <Loading label={t('Loading system status…')} />}

      {s && (
        <div className="sys-grid">
          <div className="sys-card">
            <div className="sys-card-head">
              <span className="icon-tile" style={{ width: 34, height: 34, color: TONE[backupTone] }}>
                <Archive size={18} />
              </span>
              <SectionLabel>{t('Database backup')}</SectionLabel>
            </div>
            {s.backup ? (
              <>
                <div className="sys-big" style={{ color: TONE[backupTone] }}>
                  {relTime(s.backup.completedAt)}
                </div>
                <div className="mono-meta sys-meta">
                  {s.backup.file} · {fmtBytes(s.backup.sizeBytes)} · {tn('{n} kept', '{n} kept', s.backupCount)}
                </div>
              </>
            ) : (
              <>
                <div className="sys-big" style={{ color: 'var(--red)' }}>
                  {t('none found')}
                </div>
                <div className="mono-meta sys-meta">
                  {t("no dumps in the mounted backup directory — see the README's Backups section")}
                </div>
              </>
            )}
            <button
              className="btn-ghost"
              style={{ marginTop: 12, padding: '7px 14px', fontSize: 12, alignSelf: 'flex-start' }}
              disabled={backupNow.isPending}
              onClick={() => backupNow.mutate()}
            >
              {backupNow.isPending ? t('Backing up…') : t('Back up now')}
            </button>
            {backupNow.error != null && <ErrorNote error={backupNow.error} />}
          </div>

          <div className="sys-card">
            <div className="sys-card-head">
              <span className="icon-tile" style={{ width: 34, height: 34, color: 'var(--blue)' }}>
                <Database size={18} />
              </span>
              <SectionLabel>{t('Database')}</SectionLabel>
            </div>
            <div className="sys-big">{fmtBytes(s.dbSizeBytes)}</div>
            <div className="mono-meta sys-meta">
              {[
                tn('{n} workout', '{n} workouts', s.counts.workouts ?? 0),
                tn('{n} health day', '{n} health days', s.counts.healthDays ?? 0),
                tn('{n} user', '{n} users', s.counts.users ?? 0),
              ].join(' · ')}
              <br />
              {t('v{version} · migration {migration}', {
                version: s.appVersion,
                migration: s.migrationHead ?? t('unknown', undefined, 'migration'),
              })}
            </div>
          </div>
        </div>
      )}

      <div style={{ margin: '26px 0 12px' }}>
        <SectionLabel>{t('Auth activity')}</SectionLabel>
      </div>
      {events.error != null && <ErrorNote error={events.error} />}
      {events.isLoading && <Loading label={t('Loading activity…')} />}
      {events.data && events.data.length === 0 && (
        <div className="mono-meta" style={{ padding: '14px 2px' }}>
          {t('No auth events recorded yet.')}
        </div>
      )}
      {events.data && events.data.length > 0 && (
        <div className="token-list">
          {events.data.map((e) => {
            const v = eventView(e)
            const EIcon = v.icon
            return (
              <div className="token-row" key={e.id}>
                <span className="icon-tile" style={{ width: 34, height: 34, color: TONE[v.tone] }}>
                  <EIcon size={17} />
                </span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div className="t-name" style={{ fontSize: 13.5 }}>
                    {v.text}
                  </div>
                  <div className="t-meta">
                    {relTime(e.createdAt)}
                    {e.ip ? ` · ${t('from {ip}', { ip: e.ip })}` : ''}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
