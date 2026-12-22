import { LockKey, WarningCircle } from '@phosphor-icons/react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { LogoMark } from '../components/LogoMark'
import { ApiError, api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { fmtDay } from '../lib/format'
import { t, tx } from '../lib/language'
import { MIN_PASSWORD, inviteCodeFrom, normalizeUsername, suggestUsername, usernameProblem } from '../lib/invite'
import { useInviteCheck } from '../lib/queries'
import type { LoginResponse } from '../lib/types'
import '../styles/login.css'

/**
 * The page behind an invitation link (backend/app/invites.py). Whoever opens
 * it picks a username and a password, has an account, and is signed in.
 *
 * It needs no session, and the code is read from the part of the address a
 * browser keeps to itself (after the `#`).
 */
export function Join() {
  const { user, adoptSession, logout } = useAuth()
  const navigate = useNavigate()
  const { hash } = useLocation()
  // Read once: accepting replaces the address, and the form must not lose
  // its code to a re-render in between.
  const [code] = useState(() => inviteCodeFrom(hash))
  const check = useInviteCheck(code)

  // Null until typed in: until then the form shows what the admin wrote down
  // for this person, and a username made from it.
  const [typedName, setTypedName] = useState<string | null>(null)
  const [typedUsername, setTypedUsername] = useState<string | null>(null)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // Set when accepting finds the invitation gone, which the first look did not.
  const [gone, setGone] = useState(false)

  const invitedAs = check.data?.displayName
  const displayName = typedName ?? invitedAs ?? ''
  const username = typedUsername ?? suggestUsername(invitedAs)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (code == null) return
    const problem = usernameProblem(username)
    if (problem) {
      setError(problem)
      return
    }
    if (password.length < MIN_PASSWORD) {
      setError(t('The password needs at least {n} characters', { n: MIN_PASSWORD }))
      return
    }
    if (password !== confirm) {
      setError(t('The two passwords do not match'))
      return
    }
    setBusy(true)
    setError(null)
    try {
      const res = await api.post<LoginResponse>(
        '/api/auth/invite/accept',
        { code, username: normalizeUsername(username), password, displayName: displayName.trim() || undefined },
        { auth: false },
      )
      // One browser, one account: whoever was signed in here is signed out,
      // on the server too, so no session is left behind that nothing holds.
      if (user) await logout()
      adoptSession(res)
      navigate('/welcome', { replace: true })
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setGone(true)
      } else if (err instanceof ApiError && err.status === 429) {
        setError(t('Too many attempts — wait a minute and try again'))
      } else if (err instanceof ApiError) {
        // The server says what is wrong in words: a taken name, a bad password.
        setError(err.detail)
      } else {
        setError(t('That did not work — is the server reachable?'))
      }
    } finally {
      setBusy(false)
    }
  }

  const checkFailed = check.error instanceof ApiError ? check.error.status : check.error ? 0 : null
  const invalid = code == null || gone || checkFailed === 404

  let body
  if (invalid) {
    body = (
      <>
        <div className="login-heading">{t('This invitation cannot be used')}</div>
        <div className="login-note">
          {code == null
            ? t('The link is incomplete: open it again from the message it came in.')
            : t('This invitation is no longer valid: it was used, withdrawn, or has expired.')}{' '}
          {user
            ? t('If you already made your account, it is a click away. Otherwise ask whoever invited you for a new link.')
            : t('If you already made your account, sign in. Otherwise ask whoever invited you for a new link.')}
        </div>
        {/* Opening a used link again is how many people will come back: it is the one address they were sent. */}
        <Link className="login-submit join-link" to={user ? '/' : '/login'}>
          {user ? t('Open the dashboard') : t('Sign in')}
        </Link>
      </>
    )
  } else if (checkFailed != null) {
    body = (
      <>
        <div className="login-heading">{t('The invitation could not be checked')}</div>
        <div className="login-note">
          {checkFailed === 429
            ? t('Too many attempts from this address. Wait a minute, then try again.')
            : t('The server did not answer. Check your connection, then try again.')}
        </div>
        <button className="login-submit" type="button" onClick={() => void check.refetch()}>
          {t('Try again')}
        </button>
      </>
    )
  } else if (!check.data) {
    body = <div className="login-note">{t('Checking your invitation…')}</div>
  } else {
    body = (
      <>
        <div className="login-heading">{t('{name} invited you to Loopback', { name: check.data.invitedBy })}</div>
        <div className="login-note">
          {t('Pick a username and a password. They are yours: {name} does not see the password.', {
            name: check.data.invitedBy,
          })}
        </div>
        {user && (
          <div className="login-note join-switch">
            {tx(
              'This browser is signed in as <b>{username}</b>. Making this account signs it in as the new one instead.',
              { b: (text) => <strong>{text}</strong> },
              { username: user.username },
            )}
          </div>
        )}

        <label className="login-field-label" htmlFor="your-name">{t('Your name')}</label>
        <input
          id="your-name"
          className="login-input"
          type="text"
          autoComplete="name"
          placeholder="Sam Rivera"
          value={displayName}
          onChange={(e) => setTypedName(e.target.value)}
        />
        <label className="login-field-label" htmlFor="username">{t('Username')}</label>
        <input
          id="username"
          className="login-input"
          type="text"
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          placeholder="sam"
          value={username}
          onChange={(e) => setTypedUsername(e.target.value)}
        />
        <label className="login-field-label" htmlFor="password">{t('Password (at least {n} characters)', { n: MIN_PASSWORD })}</label>
        <input
          id="password"
          className="login-input"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <label className="login-field-label" htmlFor="confirm-password">{t('Confirm password')}</label>
        <input
          id="confirm-password"
          className="login-input"
          type="password"
          autoComplete="new-password"
          style={{ marginBottom: 8 }}
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
        />

        {error && (
          <div className="login-error">
            <WarningCircle size={15} weight="fill" />
            {error}
          </div>
        )}

        <button className="login-submit" type="submit" disabled={busy}>
          {busy ? t('Making your account…') : t('Make my account')}
        </button>

        <div className="login-foot">
          <LockKey size={14} />
          {t('This invitation works once, until {date}', { date: fmtDay(check.data.expiresAt) })}
        </div>
      </>
    )
  }

  return (
    <div className="login-wrap join-wrap">
      <div className="login-glow" />
      <form className="login-card" onSubmit={onSubmit}>
        <span className="corner tl" />
        <span className="corner tr" />
        <span className="corner bl" />
        <span className="corner br" />

        <div className="login-brand">
          <LogoMark
            height={28}
            style={{ filter: 'drop-shadow(0 0 6px color-mix(in srgb, var(--accent) 50%, transparent))' }}
          />
          <div>
            <div className="brand-name">Loopback</div>
            <div className="brand-sub">{t('SELF-HOSTED TRAINING')}</div>
          </div>
        </div>

        {body}
      </form>
    </div>
  )
}
