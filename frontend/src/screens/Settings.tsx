import { Brain, Desktop, DeviceMobile, Key, Plus, SignOut, Watch } from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { useState } from 'react'
import { AppearanceCard } from '../components/AppearanceCard'
import { CoachCard, GarminWatchCard, PhoneAppCard } from '../components/ConnectCards'
import { CopyButton } from '../components/CopyButton'
import { DataExportCard } from '../components/DataExportCard'
import { GarminCard } from '../components/GarminCard'
import { usePageHeader } from '../components/PageHeader'
import { DataCoverageCard } from '../components/DataCoverageCard'
import { PreferenceToggle } from '../components/PreferenceToggle'
import { ConfirmDialog, ErrorNote, Loading, Modal, SectionLabel } from '../components/ui'
import { useAuth } from '../lib/auth'
import { clientLabel, fmtDayYear, relTime } from '../lib/format'
import {
  useChangePassword,
  useLiveness,
  useMe,
  useMintToken,
  useRevokeToken,
  useSetTimezone,
  useTimezone,
} from '../lib/queries'
import type { ApiTokenInfo } from '../lib/types'
import {
  LANGUAGE_CHOICES,
  LANGUAGE_NAMES,
  type LanguageChoice,
  setLanguageChoice,
  t,
  tn,
  tx,
  useLanguageChoice,
} from '../lib/language'
import { UNITS, type Units, setUnits, useUnits } from '../lib/units'
import { WEEK_STARTS, type WeekStart, setWeekStart, useWeekStart } from '../lib/weekStart'
import '../styles/settings.css'

const MIN_PASSWORD = 8

/**
 * The zone the athlete's days are counted in. Not a display preference: the
 * server decides with it which day a planned session, a workout that names no
 * zone of its own and "today" belong to, for the phone and the coach as well.
 * Unset reads as UTC, which is what every install did before the setting, so
 * nothing is chosen for anyone; the browser's own zone is only offered.
 */
function TimezoneCard() {
  const { data } = useTimezone()
  const save = useSetTimezone()
  const here = Intl.DateTimeFormat().resolvedOptions().timeZone
  const current = data?.timezone ?? null
  const listed = typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : []
  // The browser's list can lack its own zone or the stored one (an alias).
  const zones = [...new Set([...(current ? [current] : []), here, ...listed])]

  return (
    <div className="profile-card">
      <div style={{ flex: 1, minWidth: 160 }}>
        <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
          {t('Time zone')}
        </div>
        <div className="mono-meta" style={{ marginTop: 3 }}>
          {save.isError
            ? t('could not be saved · the server may not know this zone')
            : current
              ? t('where you live · decides which day a session or a workout is on')
              : t('not set · days are counted in UTC')}
        </div>
      </div>
      {data && !current && (
        <button
          className="btn-ghost"
          style={{ padding: '9px 16px', fontSize: 13 }}
          disabled={save.isPending}
          onClick={() => save.mutate(here)}
        >
          {t('Use {zone}', { zone: here })}
        </button>
      )}
      <select
        className="tz-select"
        aria-label={t('Time zone')}
        value={current ?? ''}
        disabled={!data || save.isPending}
        onChange={(e) => save.mutate(e.target.value || null)}
      >
        <option value="">{t('Not set (UTC)')}</option>
        {zones.map((zone) => (
          <option key={zone} value={zone}>
            {zone}
          </option>
        ))}
      </select>
    </div>
  )
}

function tokenIcon(name: string): Icon {
  const n = name.toLowerCase()
  if (n.includes('iphone') || n.includes('phone') || n.includes('ios')) return DeviceMobile
  if (n.includes('garmin') || n.includes('watch')) return Watch
  if (n.includes('mcp') || n.includes('coach')) return Brain
  if (n.includes('web') || n.includes('dashboard') || n.includes('browser')) return Desktop
  return Key
}

function tokenMeta(token: ApiTokenInfo): string {
  const parts = [
    t('created {date}', { date: fmtDayYear(token.createdAt) }),
    t('last used {when}', { when: relTime(token.lastUsedAt) }),
  ]
  const client = clientLabel(token.lastUserAgent)
  if (client) parts.push(client)
  if (token.expiresAt) {
    const date = fmtDayYear(token.expiresAt)
    const expired = new Date(token.expiresAt).getTime() < Date.now()
    parts.push(expired ? t('expired {date}', { date }) : t('expires {date}', { date }))
  } else {
    parts.push(t('no expiry'))
  }
  return parts.join(' · ')
}

function ChangePasswordModal({ onClose }: { onClose: () => void }) {
  const change = useChangePassword()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')

  const mismatch = confirm.length > 0 && next !== confirm
  const valid = current.length > 0 && next.length >= MIN_PASSWORD && next === confirm

  if (change.isSuccess) {
    const revoked = change.data.revokedTokens
    return (
      <Modal label={t('Password changed')} onClose={onClose} width={420}>
        <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
          {t('Password changed')}
        </div>
        <div style={{ fontSize: 13, color: 'var(--text-3)', lineHeight: 1.55, margin: '10px 0 22px' }}>
          {revoked > 0
            ? tn(
                '{n} other session was signed out. This device stays logged in.',
                '{n} other sessions were signed out. This device stays logged in.',
                revoked,
              )
            : t('No other sessions existed. This device stays logged in.')}
        </div>
        <button className="btn-accent" style={{ width: '100%' }} onClick={onClose}>
          {t('Done')}
        </button>
      </Modal>
    )
  }

  return (
    <Modal label={t('Change password')} onClose={onClose} width={420}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Change password')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px' }}>
        {t('Changing it signs out every other session; this device stays logged in.')}
      </div>

      <label className="field-label" htmlFor="current-password">{t('Current password')}</label>
      <input
        id="current-password"
        className="field-input"
        style={{ marginBottom: 14 }}
        type="password"
        autoComplete="current-password"
        autoFocus
        value={current}
        onChange={(e) => setCurrent(e.target.value)}
      />

      <label className="field-label" htmlFor="new-password">{t('New password (min {n} characters)', { n: MIN_PASSWORD })}</label>
      <input
        id="new-password"
        className="field-input"
        style={{ marginBottom: 14 }}
        type="password"
        autoComplete="new-password"
        value={next}
        onChange={(e) => setNext(e.target.value)}
      />

      <label className="field-label" htmlFor="confirm-new-password">{t('Confirm new password')}</label>
      <input
        id="confirm-new-password"
        className="field-input"
        type="password"
        autoComplete="new-password"
        value={confirm}
        onChange={(e) => setConfirm(e.target.value)}
      />
      {mismatch && (
        <div style={{ fontSize: 12, color: 'var(--red)', marginTop: 6 }}>{t("Passwords don't match.")}</div>
      )}

      {change.error != null && (
        <div style={{ marginTop: 12 }}>
          <ErrorNote error={change.error} />
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, marginTop: 22 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {t('Cancel')}
        </button>
        <button
          className="btn-accent"
          style={{ flex: 1 }}
          disabled={!valid || change.isPending}
          onClick={() => change.mutate({ currentPassword: current, newPassword: next })}
        >
          {change.isPending ? t('Saving…') : t('Change password')}
        </button>
      </div>
    </Modal>
  )
}

// A function, called while rendering, so the labels follow the language.
const expiryChoices = (): { label: string; days: number | null }[] => [
  { label: t('Never'), days: null },
  { label: t('30 days'), days: 30 },
  { label: t('90 days'), days: 90 },
  { label: t('1 year'), days: 365 },
]

function NewTokenModal({ onClose }: { onClose: () => void }) {
  const mint = useMintToken()
  const [name, setName] = useState('')
  const [expiryDays, setExpiryDays] = useState<number | null>(null)

  const submit = () => {
    const expiresAt =
      expiryDays == null ? undefined : new Date(Date.now() + expiryDays * 24 * 60 * 60 * 1000).toISOString()
    mint.mutate({ name: name.trim(), expiresAt })
  }

  if (mint.isSuccess) {
    return (
      <Modal label={t('Token created')} onClose={onClose} width={460}>
        <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
          {t('Token created')}
        </div>
        <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 14px' }}>
          {tx(
            "Copy it now — it's shown <b>only this once</b> and can't be retrieved later. Use it as <code>Authorization: Bearer …</code>",
            {
              b: (text) => <strong style={{ color: 'var(--amber)' }}>{text}</strong>,
              code: (text) => <span style={{ fontFamily: 'var(--font-mono)' }}>{text}</span>,
            },
          )}
        </div>
        <div className="cli-box" style={{ marginTop: 0, wordBreak: 'break-all', whiteSpace: 'pre-wrap', userSelect: 'all' }}>
          {mint.data.token}
        </div>
        <div style={{ display: 'flex', gap: 10, marginTop: 18 }}>
          <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
            {t('Done')}
          </button>
          <CopyButton text={mint.data.token} label={t('Copy token')} />
        </div>
      </Modal>
    )
  }

  return (
    <Modal label={t('New token')} onClose={onClose} width={460}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('New token')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px' }}>
        {tx(
          'For a script or integration of your own. It can do everything you can, so for an AI assistant use <b>Connect</b> instead: that token works for the coach only.',
          { b: (text) => <strong>{text}</strong> },
        )}
      </div>

      <label className="field-label" htmlFor="name">{t('Name')}</label>
      <input
        id="name"
        className="field-input"
        style={{ marginBottom: 14 }}
        placeholder={t('My script')}
        autoFocus
        value={name}
        onChange={(e) => setName(e.target.value)}
      />

      <div className="field-label">{t('Expires')}</div>
      <div style={{ display: 'flex', gap: 6 }}>
        {expiryChoices().map((c) => (
          <button
            key={c.days ?? 'never'}
            className={`filter-chip${expiryDays === c.days ? ' on' : ''}`}
            aria-pressed={expiryDays === c.days}
            style={{ flex: 1 }}
            onClick={() => setExpiryDays(c.days)}
          >
            {c.label}
          </button>
        ))}
      </div>

      {mint.error != null && (
        <div style={{ marginTop: 12 }}>
          <ErrorNote error={mint.error} />
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, marginTop: 22 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {t('Cancel')}
        </button>
        <button className="btn-accent" style={{ flex: 1 }} disabled={!name.trim() || mint.isPending} onClick={submit}>
          {mint.isPending ? t('Creating…') : t('Create token')}
        </button>
      </div>
    </Modal>
  )
}

export function Settings() {
  const { user, tokenId, logout } = useAuth()
  const { data, isLoading, error } = useMe()
  const revoke = useRevokeToken()
  const units = useUnits()
  const weekStart = useWeekStart()
  const languageChoice = useLanguageChoice()
  // Labels are built while rendering, not at module scope, so they follow the language.
  const languageLabels: Record<LanguageChoice, string> = { auto: t('Automatic'), ...LANGUAGE_NAMES }
  // One label per value, typed by the value list, so a value can't be added without one.
  const unitLabels: Record<Units, string> = { metric: t('Metric'), imperial: t('Imperial') }
  const weekStartLabels: Record<WeekStart, string> = { monday: t('Monday'), sunday: t('Sunday') }
  const [revoking, setRevoking] = useState<ApiTokenInfo | null>(null)
  const [confirmLogout, setConfirmLogout] = useState(false)
  const [changingPassword, setChangingPassword] = useState(false)
  const [mintingToken, setMintingToken] = useState(false)
  const liveness = useLiveness()

  usePageHeader(
    t('Settings'),
    data ? tn('{n} active token', '{n} active tokens', data.tokens.length) : undefined,
  )

  const me = data?.user ?? user
  const initial = (me?.displayName || me?.username || '?').charAt(0).toUpperCase()
  // Admins have no training data: nothing for a phone to sync or a coach to read.
  const isAthlete = me?.role !== 'admin'
  // And a server can switch the coach endpoint off.
  const canConnectCoach = isAthlete && liveness.data?.mcp !== false

  return (
    <div className="settings-wrap screen">
      <div style={{ marginBottom: 12 }}>
        <SectionLabel>{t('Profile')}</SectionLabel>
      </div>
      <div className="profile-card">
        <span className="avatar-lg">{initial}</span>
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 18, fontWeight: 600 }}>
            {me?.displayName || me?.username}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {me?.username} · {me?.role === 'admin' ? t('Admin') : t('Member')}
          </div>
        </div>
        <button className="btn-ghost" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setChangingPassword(true)}>
          {t('Change password')}
        </button>
      </div>

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>{t('Appearance')}</SectionLabel>
      </div>
      <AppearanceCard />

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>{t('Units')}</SectionLabel>
      </div>
      <div className="profile-card">
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Distance, pace & weight')}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t('{units} · also used by the app and your coach', {
              units: units === 'imperial' ? t('miles, min/mi, lb') : t('kilometers, min/km, kg'),
            })}
          </div>
        </div>
        <PreferenceToggle values={UNITS} labels={unitLabels} value={units} onChange={setUnits} />
      </div>

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>{t('Calendar')}</SectionLabel>
      </div>
      <div className="profile-card">
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Week starts on')}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t('first day of the week on the calendar')}
          </div>
        </div>
        <PreferenceToggle values={WEEK_STARTS} labels={weekStartLabels} value={weekStart} onChange={setWeekStart} />
      </div>
      {isAthlete && <TimezoneCard />}

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>{t('Language')}</SectionLabel>
      </div>
      <div className="profile-card">
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Dashboard language')}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t('kept in this browser · the phone app follows iOS')}
          </div>
        </div>
        <PreferenceToggle
          values={LANGUAGE_CHOICES}
          labels={languageLabels}
          value={languageChoice}
          onChange={setLanguageChoice}
        />
      </div>

      {/* The same two cards a new account is shown on its first page (Welcome.tsx). */}
      {isAthlete && me && (
        <>
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>{t('Phone app')}</SectionLabel>
          </div>
          <PhoneAppCard user={me} />
          {!me.readOnly && (
            <>
              <div style={{ marginBottom: 12 }}>
                <SectionLabel>{t('Other watches')}</SectionLabel>
              </div>
              <GarminCard />
            </>
          )}
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>{t('Data received')}</SectionLabel>
          </div>
          <DataCoverageCard />
        </>
      )}

      {/* Refused for a read-only account: it cannot make a token. */}
      {isAthlete && me && !me.readOnly && (
        <>
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>{t('Garmin watch')}</SectionLabel>
          </div>
          <GarminWatchCard />
        </>
      )}

      {canConnectCoach && (
        <>
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>{t('AI coach')}</SectionLabel>
          </div>
          <CoachCard />
        </>
      )}

      {/* Refused for a read-only account, whose password may be public. */}
      {isAthlete && me && !me.readOnly && (
        <>
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>{t('Your data')}</SectionLabel>
          </div>
          <DataExportCard />
        </>
      )}

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <SectionLabel>{t('Devices & tokens')}</SectionLabel>
        <button
          className="btn-accent"
          style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 13px', fontSize: 12 }}
          onClick={() => setMintingToken(true)}
        >
          <Plus size={14} />
          {t('New token')}
        </button>
      </div>

      {error && <ErrorNote error={error} />}
      {isLoading && <Loading label={t('Loading tokens…')} />}

      {data && (
        <div className="token-list">
          {data.tokens.map((token) => {
            const TIcon = tokenIcon(token.name)
            const isCurrent = token.id === tokenId
            const expired = token.expiresAt != null && new Date(token.expiresAt).getTime() < Date.now()
            return (
              <div className="token-row" key={token.id}>
                <span
                  className="icon-tile"
                  style={{ width: 36, height: 36, color: expired ? 'var(--faint)' : isCurrent ? 'var(--accent)' : 'var(--text-3)' }}
                >
                  <TIcon size={19} />
                </span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div className="t-name">
                    {token.name || t('Unnamed token')}
                    {isCurrent && <span className="t-this">{t('This device')}</span>}
                    {token.scope === 'coach' && (
                      <span
                        className="t-coach"
                        title={t('Works for the coach only: it cannot manage your account, your tokens or what you share.')}
                      >
                        {t('Coach only')}
                      </span>
                    )}
                    {token.scope === 'watch' && (
                      <span className="t-coach" title={t('Can read your planned sessions and nothing else.')}>
                        {t('Watch only')}
                      </span>
                    )}
                  </div>
                  <div className="t-meta">{tokenMeta(token)}</div>
                </div>
                <button
                  className="t-action"
                  style={{ color: isCurrent ? 'var(--amber)' : 'var(--red)' }}
                  onClick={() => (isCurrent ? setConfirmLogout(true) : setRevoking(token))}
                >
                  {isCurrent ? t('Log out') : expired ? t('Remove') : t('Revoke')}
                </button>
              </div>
            )
          })}
        </div>
      )}

      <div style={{ marginTop: 26 }}>
        <button className="btn-danger-outline" style={{ padding: '12px 22px', fontSize: 14 }} onClick={() => setConfirmLogout(true)}>
          <SignOut size={17} />
          {t('Log out · revoke this session')}
        </button>
      </div>

      {changingPassword && <ChangePasswordModal onClose={() => setChangingPassword(false)} />}
      {mintingToken && <NewTokenModal onClose={() => setMintingToken(false)} />}

      {revoking && (
        <ConfirmDialog
          title={t('Revoke “{name}”?', { name: revoking.name || t('this token') })}
          body={t(
            'The device using this token stops authenticating immediately. It can be re-added by logging in again on that device.',
          )}
          confirmLabel={t('Revoke')}
          busy={revoke.isPending}
          error={revoke.error}
          onCancel={() => {
            revoke.reset()
            setRevoking(null)
          }}
          onConfirm={() =>
            revoke.mutate(revoking.id, {
              onSuccess: () => setRevoking(null),
            })
          }
        />
      )}

      {confirmLogout && (
        <ConfirmDialog
          title={t('Log out?')}
          body={t("This revokes the web dashboard's token on the server and clears it from this browser.")}
          confirmLabel={t('Log out')}
          onCancel={() => setConfirmLogout(false)}
          onConfirm={() => void logout()}
        />
      )}
    </div>
  )
}
