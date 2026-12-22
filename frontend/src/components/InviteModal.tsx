import { ShareNetwork } from '@phosphor-icons/react'
import { QRCodeSVG } from 'qrcode.react'
import { useState } from 'react'
import { copyText } from '../lib/clipboard'
import { fmtDay } from '../lib/format'
import { inviteLink } from '../lib/invite'
import { t, tx } from '../lib/language'
import { checkPhoneAddress } from '../lib/phonePairing'
import { useCreateInvite, useRuntimeConfig } from '../lib/queries'
import { inviteNeeds, inviteNote, reachOf, separateSignIn } from '../lib/reach'
import { CopyButton } from './CopyButton'
import { ErrorNote, Modal } from './ui'

/**
 * Inviting someone: the admin gets a link to pass on, and whoever opens it
 * picks their own username and password. The link is shown here once, since
 * the server keeps only a hash of its code. The server's half is
 * backend/app/invites.py.
 */
export function InviteModal({ onClose }: { onClose: () => void }) {
  const create = useCreateInvite()
  const [name, setName] = useState('')
  const [address, setAddress] = useState(() => window.location.origin)
  const [noteCopied, setNoteCopied] = useState<'idle' | 'copied' | 'failed'>('idle')
  const config = useRuntimeConfig()

  const invite = create.data

  if (!invite) {
    return (
      <Modal label={t('Invite someone')} onClose={onClose} width={440}>
        <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
          {t('Invite someone')}
        </div>
        <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 20px', lineHeight: 1.5 }}>
          {t(
            'You get a link to send them. They pick their own username and password, and are then shown how to connect their phone and their coach. You never see their password.',
          )}
        </div>

        <label className="field-label" htmlFor="who-is-it-for">{t('Who is it for? (optional)')}</label>
        <input
          id="who-is-it-for"
          className="field-input"
          placeholder="Sam Rivera"
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !create.isPending) create.mutate({ displayName: name.trim() || undefined })
          }}
        />
        <div className="pair-hint">{t('Greets them by name, and tells your invitations apart while they wait.')}</div>

        {create.error != null && (
          <div style={{ marginTop: 12 }}>
            <ErrorNote error={create.error} />
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, marginTop: 22 }}>
          <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
            {t('Cancel')}
          </button>
          <button
            className="btn-accent"
            style={{ flex: 1 }}
            disabled={create.isPending}
            onClick={() => create.mutate({ displayName: name.trim() || undefined })}
          >
            {create.isPending ? t('Making the link…') : t('Make the link')}
          </button>
        </div>
      </Modal>
    )
  }

  // The link opens this dashboard, at the address it is open at now unless
  // the admin says otherwise: the server does not know its own address.
  const target = checkPhoneAddress(address, 'device')
  const link = target.url ? inviteLink(target.url, invite.code) : null
  // For an admin making their own athlete account: this browser reaches the
  // dashboard at the address it has it open at, whatever is typed below and
  // also when that is localhost, which no other device could use.
  const linkHere = inviteLink(window.location.origin, invite.code)
  const canShare = typeof navigator.share === 'function'
  // A link to a server their device cannot reach opens nothing, not even a
  // page that says why. So what the address asks of them is said here, to the
  // one person who can arrange it, and offered as a note to send along.
  const reach = reachOf(target.url)
  const needs = inviteNeeds(reach, separateSignIn(config.data?.coachSignInOrigin, window.location.origin, target.url))
  const note = link && needs.length > 0 ? inviteNote(reach, fmtDay(invite.expiresAt)) : null

  return (
    <Modal label={invite.displayName ? t('Invitation for {name}', { name: invite.displayName }) : t('Invitation link')} onClose={onClose} width={460}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {invite.displayName ? t('Invitation for {name}', { name: invite.displayName }) : t('Invitation link')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 18px', lineHeight: 1.5 }}>
        {t(
          'Send them this link, or let them scan the code with their phone’s camera. It opens a page where they pick a username and a password.',
        )}
      </div>

      {needs.length > 0 && (
        <div className="reach-needs" style={{ margin: '0 0 18px' }}>
          <div className="reach-needs-title">
            {reach?.kind === 'tailnet'
              ? t('This is a Tailscale address. Before the link opens for them, they need:')
              : t('This is a private address. Before the link opens for them, they need:')}
          </div>
          <ol>
            {needs.map((need) => (
              <li key={need.lead}>
                <strong>{need.lead}</strong> {need.body}
              </li>
            ))}
          </ol>
          {note && link && (
            <div className="reach-send">
              <span>{t('Their part of this, written for them:')}</span>
              <button
                onClick={() =>
                  void copyText(`${note}\n${link}`).then((ok) => setNoteCopied(ok ? 'copied' : 'failed'))
                }
              >
                {noteCopied === 'copied'
                  ? t('Copied')
                  : noteCopied === 'failed'
                    ? t('Could not copy')
                    : t('Copy the link with instructions')}
              </button>
            </div>
          )}
        </div>
      )}

      <div className={link ? 'pair-qr' : 'pair-qr pair-qr-off'}>
        {link ? (
          <QRCodeSVG value={link} size={212} level="M" bgColor="#ffffff" fgColor="#000000" />
        ) : (
          <div className="pair-qr-empty">{t('Enter an address below to show the link to send.')}</div>
        )}
      </div>

      {link && (
        <>
          <div className="pair-meta">
            <span>{t('Works once · good until {date}', { date: fmtDay(invite.expiresAt) })}</span>
          </div>
          <div className="cli-box invite-link">{link}</div>
          <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
            <CopyButton key={link} text={link} label={t('Copy link')} />
            {canShare && (
              <button
                className="btn-ghost"
                style={{ flex: 1 }}
                // Cancelling the share sheet rejects, which is not an error.
                onClick={() =>
                  void navigator
                    .share({ title: t('Loopback invitation'), ...(note ? { text: note } : {}), url: link })
                    .catch(() => {})
                }
              >
                <ShareNetwork size={15} />
                {t('Share…')}
              </button>
            )}
          </div>
        </>
      )}

      <div className="field-label" style={{ marginTop: 18 }}>
        {t('Server address in the link')}
      </div>
      <input
        className="field-input"
        style={{ fontFamily: 'var(--font-mono)', fontSize: 12.5 }}
        spellCheck={false}
        autoCapitalize="off"
        autoCorrect="off"
        value={address}
        onChange={(e) => {
          setAddress(e.target.value)
          setNoteCopied('idle')
        }}
      />
      <div className={target.problem ? 'pair-hint pair-hint-warn' : 'pair-hint'}>
        {target.problem ??
          (needs.length > 0
            ? t(
                'The link opens this dashboard, so their device has to be able to reach this address. What that takes is listed above.',
              )
            : t(
                'The link opens this dashboard, so their device has to be able to reach this address. A public address asks nothing more of them. One that only works on your network or VPN needs their device on it.',
              ))}
      </div>

      <p className="connect-warn" style={{ marginTop: 16 }}>
        {tx(
          'The link is shown <b>only now</b>. If it gets lost, withdraw the invitation under Waiting invitations and make a new one. Making your own athlete account? <a>Open the link in this browser</a>.',
          {
            b: (text) => <strong style={{ color: 'var(--amber)' }}>{text}</strong>,
            a: (text) => (
              <a href={linkHere} style={{ color: 'var(--accent)' }}>
                {text}
              </a>
            ),
          },
        )}
      </p>

      <button className="btn-ghost" style={{ width: '100%', marginTop: 16 }} onClick={onClose}>
        {t('Done')}
      </button>
    </Modal>
  )
}
