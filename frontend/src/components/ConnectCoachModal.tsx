import { ArrowSquareOut, DownloadSimple } from '@phosphor-icons/react'
import { useState } from 'react'
import { api } from '../lib/api'
import { COACH_CLIENTS, buildCoachSetup, coachClientLabel, coachUrl, signsIn } from '../lib/coachSetup'
import type { CoachClientId } from '../lib/coachSetup'
import { t, tx } from '../lib/language'
import { useCanReach, useMintToken, useRuntimeConfig } from '../lib/queries'
import { separateSignIn } from '../lib/reach'
import { CopyButton } from './CopyButton'
import { ErrorNote, Modal } from './ui'

/**
 * The Claude Desktop extension, made by the server with this dashboard's
 * address filled in. Fetched rather than linked: the endpoint wants the
 * bearer token, which a plain link cannot send.
 */
function DownloadExtensionButton() {
  const [state, setState] = useState<'idle' | 'busy' | 'failed'>('idle')

  async function download() {
    setState('busy')
    try {
      const blob = await api.blob('/api/coach/claude-desktop.mcpb', { serverUrl: window.location.origin })
      const href = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = href
      link.download = 'loopback-coach.mcpb'
      document.body.appendChild(link)
      link.click()
      link.remove()
      // Not at once: the browser reads the blob after the click returns.
      setTimeout(() => URL.revokeObjectURL(href), 10_000)
      setState('idle')
    } catch {
      setState('failed')
    }
  }

  return (
    <button className="btn-accent" style={{ flex: 1 }} disabled={state === 'busy'} onClick={() => void download()}>
      <DownloadSimple size={15} />
      {state === 'busy' ? t('Preparing…') : state === 'failed' ? t('Try again') : t('Download')}
    </button>
  )
}

export function ConnectCoachModal({ onClose }: { onClose: () => void }) {
  const mint = useMintToken()
  const [client, setClient] = useState<CoachClientId>('claude-desktop')
  const clientName = COACH_CLIENTS.find((c) => c.id === client)?.label ?? ''
  const config = useRuntimeConfig()
  const ownUrl = coachUrl(window.location.origin)
  const token = mint.data?.token
  // An assistant that signs in for itself gets its token from the server, so
  // its setup is shown at once. It runs elsewhere, which is why it is given
  // the server's public address when that is not the one this page is on.
  const signIn = signsIn(client)
  const url = signIn ? (config.data?.coachUrl ?? ownUrl) : ownUrl
  const setup = signIn ? buildCoachSetup(client, url, '') : token ? buildCoachSetup(client, url, token) : null
  // The assistant sends the athlete to the server to sign in. On a server
  // whose sign-in page is at another address than this dashboard, a device
  // that got this far may still get nothing there, and the browser says
  // nothing about why. So the address is named, and tried from here.
  const signInOrigin = config.data?.coachSignInOrigin ?? null
  const signInAt = signIn ? separateSignIn(signInOrigin, window.location.origin) : null
  const signInReach = useCanReach(signInAt ? signInOrigin : null)
  const locked = token != null || mint.isPending

  return (
    <Modal label={t('Connect your coach')} onClose={onClose} width={560}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Connect your coach')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 16px' }}>
        {t('Let an AI assistant read your training data and plan with you. Pick the app you use.')}
      </div>

      <div className="connect-clients">
        {COACH_CLIENTS.map((c) => (
          <button
            key={c.id}
            className={`filter-chip${client === c.id ? ' on' : ''}`}
            aria-pressed={client === c.id}
            // The token is named after the client it was created for, so from
            // the moment the request is sent the choice is fixed: another app
            // gets its own token, which keeps each one identifiable and
            // revocable on its own.
            disabled={locked && client !== c.id}
            style={locked && client !== c.id ? { opacity: 0.4, cursor: 'default' } : undefined}
            onClick={() => setClient(c.id)}
          >
            {coachClientLabel(c)}
          </button>
        ))}
      </div>

      {setup ? (
        <>
          <ol className="connect-steps">
            {setup.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          {setup.note && <p className="connect-note">{setup.note}</p>}
          {signInAt && (
            <p className="connect-note" style={{ marginTop: 0 }}>
              {tx(
                'To sign in, Claude sends you to <code>{host}</code> on port {port}, which is not the address this dashboard is open at. The device you approve on has to be able to reach it.',
                {
                  code: (text) => (
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-3)' }}>{text}</span>
                  ),
                },
                { host: signInAt.host, port: signInAt.port },
              )}{' '}
              {signInReach.data === true && <span style={{ color: 'var(--green)' }}>{t('This one can.')}</span>}
              {signInReach.data === false && (
                <span style={{ color: 'var(--amber)' }}>
                  {signInAt.kind === 'tailnet'
                    ? t(
                        'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first: on Tailscale, a rule for that address and port.',
                      )
                    : t(
                        'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first.',
                      )}
                </span>
              )}
            </p>
          )}
          {setup.snippet != null && <div className="cli-box connect-snippet">{setup.snippet}</div>}
          {!setup.snippetHasToken && token && (
            <div
              className="cli-box connect-snippet"
              style={{ marginTop: setup.snippet != null ? 10 : 0, wordBreak: 'break-all', whiteSpace: 'pre-wrap' }}
            >
              {token}
            </div>
          )}
          {token ? (
            <p className="connect-warn">
              {setup.snippetHasToken
                ? tx(
                    'This contains your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.',
                    { b: (text) => <strong style={{ color: 'var(--amber)' }}>{text}</strong> },
                  )
                : tx(
                    'This is your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.',
                    { b: (text) => <strong style={{ color: 'var(--amber)' }}>{text}</strong> },
                  )}
            </p>
          ) : (
            <p className="connect-note" style={{ marginTop: 12 }}>
              {t(
                'Nothing to copy but the address: once you approve, the connection appears under Devices & tokens, where you can remove it.',
              )}
            </p>
          )}
          {/* Wraps, so a third button goes on a line of its own on a phone
              rather than squeezing all three labels onto two lines each. */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 18 }}>
            <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
              {t('Done')}
            </button>
            {!setup.snippetHasToken && token && <CopyButton key={`${client}-token`} text={token} label={t('Copy token')} />}
            {setup.snippet != null && (
              <CopyButton
                key={client}
                text={setup.snippet}
                label={setup.signIn ? t('Copy address') : setup.snippetHasToken ? t('Copy') : t('Copy config')}
              />
            )}
            {setup.extension && <DownloadExtensionButton />}
            {setup.openLink && (
              // A new tab, so the dashboard stays open for the sign-in that
              // Claude sends the athlete back here for.
              <a
                className="btn-accent"
                style={{ flex: 1, minWidth: 150, textDecoration: 'none' }}
                href={setup.openLink.href}
                target="_blank"
                rel="noreferrer"
              >
                <ArrowSquareOut size={15} />
                {setup.openLink.label}
              </a>
            )}
          </div>
        </>
      ) : (
        <>
          <div style={{ fontSize: 13, color: 'var(--text-3)', lineHeight: 1.55 }}>
            {tx(
              'This creates a token named <b>{name}</b> and shows the setup for it. The token works for the coach only: it cannot manage your account or your other tokens. The coach connects to <code>{url}</code>, so the app has to be able to reach this address.',
              {
                b: (text) => <strong>{text}</strong>,
                code: (text) => <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{text}</span>,
              },
              { name: `Coach · ${clientName}`, url },
            )}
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
            <button
              className="btn-accent"
              style={{ flex: 1 }}
              disabled={mint.isPending}
              onClick={() => mint.mutate({ name: `Coach · ${clientName}`, scope: 'coach' })}
            >
              {mint.isPending ? t('Creating…') : t('Create token & show setup')}
            </button>
          </div>
        </>
      )}
    </Modal>
  )
}
