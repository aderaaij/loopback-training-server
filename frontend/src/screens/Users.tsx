import { CaretDown, CaretRight, EnvelopeSimple, Key, Plus, UsersThree } from '@phosphor-icons/react'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { InviteModal } from '../components/InviteModal'
import { usePageHeader } from '../components/PageHeader'
import { ConfirmDialog, ErrorNote, Loading, Modal, SectionLabel } from '../components/ui'
import { useAuth } from '../lib/auth'
import { clientLabel, fmtDay, fmtNumber, relTime } from '../lib/format'
import { t, tn, tx } from '../lib/language'
import {
  useAdminInvites,
  useAdminRevokeToken,
  useAdminUserTokens,
  useAdminUsers,
  useCreateUser,
  useDeleteUser,
  useResetUserPassword,
  useSetUserActive,
  useWithdrawInvite,
} from '../lib/queries'
import type { AdminTokenRow, AdminUserRow, Invite } from '../lib/types'
import '../styles/settings.css'

const MIN_PASSWORD = 8

function CreateUserModal({ onClose }: { onClose: () => void }) {
  const create = useCreateUser()
  const [displayName, setDisplayName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isAdmin, setIsAdmin] = useState(false)

  const uname = username.trim().toLowerCase()
  const valid = uname.length > 0 && !/\s/.test(uname) && password.length >= MIN_PASSWORD

  const submit = () =>
    create.mutate(
      {
        username: uname,
        password,
        displayName: displayName.trim() || undefined,
        role: isAdmin ? 'admin' : 'user',
      },
      { onSuccess: onClose },
    )

  return (
    <Modal label={t('Create an account by hand')} onClose={onClose} width={460}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Create an account by hand')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px', lineHeight: 1.5 }}>
        {t(
          'You choose the username and the password and pass them on. An invitation lets someone choose their own; this is for another admin, or an account nobody will open a link for.',
        )}
      </div>

      <label className="field-label" htmlFor="display-name">{t('Display name')}</label>
      <input
        id="display-name"
        className="field-input"
        style={{ marginBottom: 14 }}
        placeholder="Sam Rivera"
        value={displayName}
        onChange={(e) => setDisplayName(e.target.value)}
      />

      <div style={{ display: 'flex', gap: 12, marginBottom: 14 }}>
        <div style={{ flex: 1 }}>
          <label className="field-label" htmlFor="username">{t('Username')}</label>
          <input
            id="username"
            className="field-input"
            placeholder="sam"
            autoCapitalize="none"
            autoCorrect="off"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </div>
        <div style={{ flex: 1 }}>
          <div className="field-label">{t('Role')}</div>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className={`filter-chip${!isAdmin ? ' on' : ''}`} aria-pressed={!isAdmin} style={{ flex: 1 }} onClick={() => setIsAdmin(false)}>
              {t('Member')}
            </button>
            <button className={`filter-chip${isAdmin ? ' on' : ''}`} aria-pressed={isAdmin} style={{ flex: 1 }} onClick={() => setIsAdmin(true)}>
              {t('Admin')}
            </button>
          </div>
        </div>
      </div>

      <label className="field-label" htmlFor="password">{t('Password (min {n} characters)', { n: MIN_PASSWORD })}</label>
      <input
        id="password"
        className="field-input"
        type="password"
        autoComplete="new-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />

      {create.error != null && (
        <div style={{ marginTop: 12 }}>
          <ErrorNote error={create.error} />
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, marginTop: 22 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {t('Cancel')}
        </button>
        <button className="btn-accent" style={{ flex: 1 }} disabled={!valid || create.isPending} onClick={submit}>
          {create.isPending ? t('Creating…') : t('Create account')}
        </button>
      </div>
    </Modal>
  )
}

function ResetPasswordModal({ user, onClose }: { user: AdminUserRow; onClose: () => void }) {
  const reset = useResetUserPassword()
  const [password, setPassword] = useState('')

  return (
    <Modal label={t('Reset password')} onClose={onClose} width={420}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Reset password')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px' }}>
        {tx(
          'Set a new password for <b>{name}</b>. Their devices stay logged in — only the password changes.',
          { b: (text) => <strong style={{ color: 'var(--text-3)' }}>{text}</strong> },
          { name: user.displayName || user.username },
        )}
      </div>

      <label className="field-label" htmlFor="new-password">{t('New password (min {n} characters)', { n: MIN_PASSWORD })}</label>
      <input
        id="new-password"
        className="field-input"
        type="password"
        autoComplete="new-password"
        autoFocus
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />

      {reset.error != null && (
        <div style={{ marginTop: 12 }}>
          <ErrorNote error={reset.error} />
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, marginTop: 22 }}>
        <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
          {t('Cancel')}
        </button>
        <button
          className="btn-accent"
          style={{ flex: 1 }}
          disabled={password.length < MIN_PASSWORD || reset.isPending}
          onClick={() => reset.mutate({ id: user.id, password }, { onSuccess: onClose })}
        >
          {reset.isPending ? t('Saving…') : t('Set password')}
        </button>
      </div>
    </Modal>
  )
}

function UserTokensPanel({ user }: { user: AdminUserRow }) {
  const tokens = useAdminUserTokens(user.id)
  const revoke = useAdminRevokeToken()
  const [revoking, setRevoking] = useState<AdminTokenRow | null>(null)

  return (
    <div className="u-tokens-panel">
      {tokens.error != null && <ErrorNote error={tokens.error} />}
      {tokens.isLoading && <Loading label={t('Loading tokens…')} />}
      {tokens.data && tokens.data.length === 0 && (
        <div className="mono-meta" style={{ padding: '6px 2px' }}>
          {t('No tokens — no device is logged in for this account.')}
        </div>
      )}
      {tokens.data?.map((token) => {
        const expired = token.expiresAt != null && new Date(token.expiresAt).getTime() < Date.now()
        return (
          <div className="token-row" key={token.id} style={{ padding: '9px 2px' }}>
            <span className="icon-tile" style={{ width: 30, height: 30, color: expired ? 'var(--faint)' : 'var(--text-3)' }}>
              <Key size={15} />
            </span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="t-name" style={{ fontSize: 13 }}>
                {token.name || t('Unnamed token')}
                {token.scope === 'coach' && <span className="t-coach">{t('Coach only')}</span>}
                {token.scope === 'watch' && <span className="t-coach">{t('Watch only')}</span>}
              </div>
              <div className="t-meta" title={token.lastUserAgent ?? undefined}>
                {[
                  t('last used {when}', { when: relTime(token.lastUsedAt) }),
                  clientLabel(token.lastUserAgent),
                  token.expiresAt
                    ? expired
                      ? t('expired {date}', { date: fmtDay(token.expiresAt) })
                      : t('expires {date}', { date: fmtDay(token.expiresAt) })
                    : null,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </div>
            </div>
            <button className="t-action" style={{ color: 'var(--red)' }} onClick={() => setRevoking(token)}>
              {expired ? t('Remove') : t('Revoke')}
            </button>
          </div>
        )
      })}
      {revoking && (
        <ConfirmDialog
          title={t('Revoke “{name}” for {user}?', {
            name: revoking.name || t('this token'),
            user: user.displayName || user.username,
          })}
          body={t(
            'The device using this token stops authenticating immediately. They can log in again on that device to re-add it.',
          )}
          confirmLabel={t('Revoke')}
          busy={revoke.isPending}
          error={revoke.error}
          onCancel={() => {
            revoke.reset()
            setRevoking(null)
          }}
          onConfirm={() =>
            revoke.mutate(
              { userId: user.id, tokenId: revoking.id },
              { onSuccess: () => setRevoking(null) },
            )
          }
        />
      )}
    </div>
  )
}

function syncMeta(u: AdminUserRow): string | null {
  if (u.role === 'admin') return null // admins aren't athletes — nothing syncs
  const workout = u.lastWorkoutSyncAt ? relTime(u.lastWorkoutSyncAt) : t('never')
  const health = u.lastHealthDate ? fmtDay(u.lastHealthDate) : t('never')
  return t('sync {workout} · health {health}', { workout, health })
}

/** A kind of data an athlete can share; one the dashboard does not know shows as it was sent. */
function consentLabel(domain: string): string {
  switch (domain) {
    case 'recovery':
      return t('recovery')
    case 'body':
      return t('body')
    case 'activity':
      return t('activity')
    case 'nutrition':
      return t('nutrition')
    default:
      return domain
  }
}

/** What the athlete shares with the coach — and whether they've ever said.
 *
 * "not reported" is the line that matters: the server defaults to sharing
 * everything, so an app that has never managed to push its choice looks
 * identical to one that chose everything. Without this it stays invisible. */
function consentMeta(u: AdminUserRow): string | null {
  if (u.role === 'admin') return null // admins have no data to share
  const shared = u.dataConsent.filter((d) => d !== 'training')
  const list = shared.length ? shared.map(consentLabel).join(', ') : t('training only')
  return u.dataConsentReportedAt ? t('shares {list}', { list }) : t('shares {list} · not reported', { list })
}

/** The invitations nobody has used yet, each of which can be withdrawn. */
function WaitingInvites({ invites }: { invites: Invite[] }) {
  const withdraw = useWithdrawInvite()
  const [withdrawing, setWithdrawing] = useState<Invite | null>(null)

  return (
    <>
      <div style={{ margin: '26px 0 12px' }}>
        <SectionLabel>{t('Waiting invitations')}</SectionLabel>
      </div>
      <div className="token-list">
        {invites.map((i) => (
          <div className="token-row" key={i.id}>
            <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--text-3)' }}>
              <EnvelopeSimple size={19} />
            </span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="t-name">{i.displayName ? t('For {name}', { name: i.displayName }) : t('Invitation')}</div>
              <div className="t-meta">
                {t('made by {name} {when} · not used yet · good until {date}', {
                  name: i.createdBy,
                  when: relTime(i.createdAt),
                  date: fmtDay(i.expiresAt),
                })}
              </div>
            </div>
            <button className="t-action" style={{ color: 'var(--red)' }} onClick={() => setWithdrawing(i)}>
              {t('Withdraw')}
            </button>
          </div>
        ))}
      </div>
      {withdrawing && (
        <ConfirmDialog
          title={
            withdrawing.displayName
              ? t('Withdraw the invitation for {name}?', { name: withdrawing.displayName })
              : t('Withdraw this invitation?')
          }
          body={t('Its link stops working at once. Whoever still opens it is told the invitation is no longer valid.')}
          confirmLabel={t('Withdraw')}
          busy={withdraw.isPending}
          error={withdraw.error}
          onCancel={() => {
            withdraw.reset()
            setWithdrawing(null)
          }}
          onConfirm={() => withdraw.mutate(withdrawing.id, { onSuccess: () => setWithdrawing(null) })}
        />
      )}
    </>
  )
}

/** What goes with an account, said before it is deleted. */
function deletionSummary(u: AdminUserRow): string {
  if (u.role === 'admin') {
    return t('The account is removed, and invitation links this admin made that are still waiting stop working.')
  }
  if (u.workoutCount > 0) {
    return tn(
      'The account is removed with everything stored for it: {count} workout, health data, plans, notes, shoes and settings.',
      'The account is removed with everything stored for it: {count} workouts, health data, plans, notes, shoes and settings.',
      u.workoutCount,
      { count: fmtNumber(u.workoutCount, 0, true) },
    )
  }
  // No workouts, but health days, a plan or notes may still be there.
  return t('The account is removed with anything stored for it. It holds no workouts.')
}

export function Users() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const queryClient = useQueryClient()
  const adminUsers = useAdminUsers(isAdmin)
  const invites = useAdminInvites(isAdmin)
  const setActive = useSetUserActive()
  const deleteUser = useDeleteUser()
  const [inviteOpen, setInviteOpen] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [resetting, setResetting] = useState<AdminUserRow | null>(null)
  const [deactivating, setDeactivating] = useState<AdminUserRow | null>(null)
  const [deleting, setDeleting] = useState<AdminUserRow | null>(null)
  const [expandedId, setExpandedId] = useState<string | null>(null)

  usePageHeader(t('User management'), t('household accounts'))

  if (!isAdmin) return <Navigate to="/" replace />

  const rows = adminUsers.data ?? []

  return (
    <div className="users-wrap screen">
      <div className="users-head">
        <SectionLabel>{t('Household members')}</SectionLabel>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn-ghost" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setCreateOpen(true)}>
            <Plus size={15} weight="bold" />
            {t('Create by hand')}
          </button>
          <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setInviteOpen(true)}>
            <EnvelopeSimple size={15} weight="bold" />
            {t('Invite someone')}
          </button>
        </div>
      </div>

      {adminUsers.error != null && <ErrorNote error={adminUsers.error} />}
      {/* Reactivating has no dialog to say it in. */}
      {setActive.error != null && !deactivating && <ErrorNote error={setActive.error} />}
      {adminUsers.isLoading && <Loading label={t('Loading members…')} />}

      {adminUsers.data && (
        <div className="users-table">
          <div className="u-head">
            <span>{t('Member')}</span>
            <span className="hide-sm">{t('Role')}</span>
            <span>{t('Tokens')}</span>
            <span className="hide-sm">{t('Last seen')}</span>
            <span>{t('Status')}</span>
            <span style={{ textAlign: 'right' }}>{t('Actions')}</span>
          </div>
          {rows.map((u) => {
            const isSelf = u.id === user?.id
            const expanded = expandedId === u.id
            const sync = syncMeta(u)
            const consent = consentMeta(u)
            return (
              <div key={u.id}>
              <div className="u-row" style={u.isActive ? undefined : { opacity: 0.55 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0 }}>
                  <span
                    className="avatar-lg"
                    style={{ width: 38, height: 38, fontSize: 15, borderRadius: 11, color: u.role === 'admin' ? 'var(--accent)' : 'var(--blue)' }}
                  >
                    {(u.displayName || u.username).charAt(0).toUpperCase()}
                  </span>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 14.5, fontWeight: 600 }}>
                      {u.displayName || u.username}
                      {isSelf && <span className="t-this" style={{ marginLeft: 8 }}>{t('You')}</span>}
                    </div>
                    <div className="mono-meta" style={{ fontSize: 10.5 }}>
                      {u.username}
                    </div>
                  </div>
                </div>
                <span
                  className="hide-sm"
                  style={{ fontSize: 12.5, fontWeight: 600, color: u.role === 'admin' ? 'var(--accent)' : 'var(--text-3)' }}
                >
                  {u.role === 'admin' ? t('Admin') : t('Member')}
                </span>
                <button
                  className="mono-meta u-tokens-toggle"
                  style={{ fontSize: 12.5 }}
                  title={t("Show this member's tokens")}
                  aria-expanded={expanded}
                  onClick={() => setExpandedId(expanded ? null : u.id)}
                >
                  <span className="only-sm">{t('Tokens')}</span>
                  {u.tokenCount}
                  {expanded ? <CaretDown size={11} weight="bold" /> : <CaretRight size={11} weight="bold" />}
                </button>
                <span className="hide-sm" style={{ minWidth: 0 }}>
                  <span className="mono-meta" style={{ fontSize: 11.5, display: 'block' }}>
                    {u.lastSeenAt ? relTime(u.lastSeenAt) : t('never')}
                  </span>
                  {sync && (
                    <span className="mono-meta" style={{ fontSize: 10, display: 'block', color: 'var(--faint)', marginTop: 2 }}>
                      {sync}
                    </span>
                  )}
                  {consent && (
                    <span
                      className="mono-meta"
                      style={{
                        fontSize: 10,
                        display: 'block',
                        color: u.dataConsentReportedAt ? 'var(--faint)' : 'var(--amber)',
                        marginTop: 2,
                      }}
                    >
                      {consent}
                    </span>
                  )}
                </span>
                <span className="u-status">
                  <span
                    className="status-pill"
                    style={{
                      color: u.isActive ? 'var(--green-ink)' : 'var(--muted)',
                      background: u.isActive ? 'color-mix(in srgb, var(--green) 14%, transparent)' : 'var(--row-line)',
                    }}
                  >
                    {u.isActive ? t('Active') : t('Off')}
                  </span>
                  {u.readOnly && (
                    <span
                      className="status-pill"
                      style={{ color: 'var(--amber-ink)', background: 'color-mix(in srgb, var(--amber) 12%, transparent)' }}
                      title={t('This account can be looked at and not changed')}
                    >
                      {t('Read-only')}
                    </span>
                  )}
                </span>
                <span className="u-actions">
                  <button className="t-action" style={{ color: 'var(--amber)' }} onClick={() => setResetting(u)}>
                    {t('Reset password')}
                  </button>
                  {!isSelf &&
                    (u.isActive ? (
                      <button className="t-action" style={{ color: 'var(--red)' }} onClick={() => {
                          setActive.reset()
                          setDeactivating(u)
                        }}>
                        {t('Deactivate')}
                      </button>
                    ) : (
                      <>
                        <button
                          className="t-action"
                          style={{ color: 'var(--green)' }}
                          disabled={setActive.isPending}
                          onClick={() => setActive.mutate({ id: u.id, isActive: true })}
                        >
                          {t('Reactivate')}
                        </button>
                        {/* Only here: the server refuses an account that is still active. */}
                        <button
                          className="t-action"
                          style={{ color: 'var(--red)' }}
                          onClick={() => {
                            deleteUser.reset()
                            setDeleting(u)
                          }}
                        >
                          {t('Delete')}
                        </button>
                      </>
                    ))}
                </span>
              </div>
              {expanded && <UserTokensPanel user={u} />}
              </div>
            )
          })}
        </div>
      )}

      <div style={{ marginTop: 14, fontSize: 12, color: 'var(--faint)', lineHeight: 1.5, display: 'flex', gap: 8, alignItems: 'center' }}>
        <UsersThree size={15} style={{ flexShrink: 0 }} />
        {t(
          'Deactivating a member revokes all their tokens — their devices stop authenticating immediately. A deactivated account keeps its data and can be reactivated, or deleted for good. Nobody can register on their own: an account is made here, or by someone you gave an invitation link.',
        )}
      </div>

      {invites.error != null && (
        <div style={{ marginTop: 14 }}>
          <ErrorNote error={invites.error} />
        </div>
      )}
      {invites.data != null && invites.data.length > 0 && <WaitingInvites invites={invites.data} />}

      {inviteOpen && (
        <InviteModal
          onClose={() => {
            setInviteOpen(false)
            // Someone may have used the link while it was on screen.
            void queryClient.invalidateQueries({ queryKey: ['admin-users'] })
            void queryClient.invalidateQueries({ queryKey: ['admin-invites'] })
          }}
        />
      )}
      {createOpen && <CreateUserModal onClose={() => setCreateOpen(false)} />}
      {resetting && <ResetPasswordModal user={resetting} onClose={() => setResetting(null)} />}
      {deleting && (
        <ConfirmDialog
          title={t('Delete {name} for good?', { name: deleting.displayName || deleting.username })}
          body={
            <>
              {deletionSummary(deleting)}{' '}
              {tx(
                'This cannot be undone. The username <b>{username}</b> becomes free for a new account. Backups made before now still hold the account until they are replaced by newer ones.',
                { b: (text) => <b>{text}</b> },
                { username: deleting.username },
              )}
              {deleteUser.error != null && (
                <div style={{ marginTop: 12 }}>
                  <ErrorNote error={deleteUser.error} />
                </div>
              )}
            </>
          }
          confirmLabel={t('Delete for good')}
          busy={deleteUser.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() =>
            deleteUser.mutate(deleting.id, {
              onSuccess: () => {
                if (expandedId === deleting.id) setExpandedId(null)
                setDeleting(null)
              },
            })
          }
        />
      )}
      {deactivating && (
        <ConfirmDialog
          title={t('Deactivate {name}?', { name: deactivating.displayName || deactivating.username })}
          body={t(
            'All their tokens are revoked — every device stops authenticating immediately. Their data is kept and the account can be reactivated later, or deleted for good.',
          )}
          confirmLabel={t('Deactivate')}
          busy={setActive.isPending}
          error={setActive.error}
          onCancel={() => {
            setActive.reset()
            setDeactivating(null)
          }}
          onConfirm={() =>
            setActive.mutate(
              { id: deactivating.id, isActive: false },
              { onSuccess: () => setDeactivating(null) },
            )
          }
        />
      )}
    </div>
  )
}
