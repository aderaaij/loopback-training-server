import { ArrowsClockwise, CheckCircle, DeviceMobile } from '@phosphor-icons/react'
import { useQueryClient } from '@tanstack/react-query'
import { QRCodeSVG } from 'qrcode.react'
import { useEffect, useState } from 'react'
import { ApiError } from '../lib/api'
import { t, tx } from '../lib/language'
import { checkPhoneAddress, onApplePhone, pairingLink } from '../lib/phonePairing'
import { usePairingStatus } from '../lib/queries'
import { phoneHint, reachOf } from '../lib/reach'
import type { useCreatePairingCode } from '../lib/queries'
import type { AuthUser } from '../lib/types'
import { ErrorNote, Modal } from './ui'

/** The time now, kept current once a second, for the countdown. */
function useNow(): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  return now
}

function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

/**
 * Signs the phone app in without typing: a QR code holding this server's
 * address and a code that works once, for a few minutes. The app trades the
 * code for a token of its own, so nothing that stays valid is ever on screen.
 * The server's half is backend/app/pairing.py.
 */
export function ConnectPhoneModal({
  create,
  user,
  onClose,
}: {
  /**
   * The request for a code, owned by the screen that opens this dialog and
   * started by the click that opens it. Not started from an effect in here:
   * in development React mounts a component twice, and the request made by
   * the first mount would be answered to nobody.
   */
  create: ReturnType<typeof useCreatePairingCode>
  /** Whose code it is: the signed-in athlete. */
  user: AuthUser
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const now = useNow()
  const [address, setAddress] = useState(() => window.location.origin)
  const { mutate } = create

  const code = create.data
  const status = usePairingStatus(code?.id)
  const connected = status.data?.status === 'connected'
  // Counted from when the code was asked for, so a little early at worst.
  const secondsLeft = code
    ? Math.min(code.expiresIn, Math.max(0, Math.ceil((create.submittedAt + code.expiresIn * 1000 - now) / 1000)))
    : 0
  // A 404 is a code that a newer one replaced, from another tab for instance.
  const replaced = status.error instanceof ApiError && status.error.status === 404
  const expired = code != null && !connected && (secondsLeft === 0 || status.data?.status === 'expired' || replaced)

  // The phone's token is new in the list behind this dialog.
  useEffect(() => {
    if (connected) void queryClient.invalidateQueries({ queryKey: ['me'] })
  }, [connected, queryClient])

  const target = checkPhoneAddress(address)
  const link = code && target.url ? pairingLink(target.url, code.code, user.username) : null

  if (connected) {
    return (
      <Modal label={t('Connect the phone app')} onClose={onClose} width={420}>
        <div className="pair-done">
          <CheckCircle size={44} weight="fill" color="var(--green)" />
          <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
            {status.data?.deviceName
              ? t('{device} is connected', { device: status.data.deviceName })
              : t('Your phone is connected')}
          </div>
          <div style={{ fontSize: 13, color: 'var(--text-3)', lineHeight: 1.55 }}>
            {t('It is signed in as you and listed under Devices & tokens, where you can remove it again.')}
          </div>
        </div>
        <button className="btn-accent" style={{ width: '100%', marginTop: 22 }} onClick={onClose}>
          {t('Done')}
        </button>
      </Modal>
    )
  }

  return (
    <Modal label={t('Connect the phone app')} onClose={onClose} width={440}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Connect the phone app')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 18px', lineHeight: 1.5 }}>
        {tx(
          'Open Loopback on your iPhone, tap <b>Scan QR code</b> on the sign-in screen and point it at this code. It signs the phone in as <b>{name}</b>, with no address or password to type.',
          { b: (text) => <strong>{text}</strong> },
          { name: user.displayName || user.username },
        )}
      </div>

      {/* A phone cannot scan its own screen, so there the link comes first.
          Without the app it opens the app's site, hence the new tab, and
          hence no referrer: that site has no business knowing this
          dashboard's address. */}
      {link && !expired && onApplePhone() && (
        <a className="btn-accent pair-open" href={link} target="_blank" rel="noopener noreferrer">
          <DeviceMobile size={16} />
          {t('Open in Loopback on this phone')}
        </a>
      )}

      <div className={link && !expired ? 'pair-qr' : 'pair-qr pair-qr-off'}>
        {link && !expired ? (
          <QRCodeSVG value={link} size={212} level="M" bgColor="#ffffff" fgColor="#000000" />
        ) : (
          <div className="pair-qr-empty">
            {create.isPending ? (
              t('Making a code…')
            ) : expired ? (
              <>
                <span>{t('This code has expired.')}</span>
                <button className="btn-accent" style={{ padding: '8px 14px', fontSize: 12.5 }} onClick={() => mutate()}>
                  <ArrowsClockwise size={14} />
                  {t('New code')}
                </button>
              </>
            ) : create.error != null ? (
              <>
                <span>{t('No code could be made.')}</span>
                <button className="btn-accent" style={{ padding: '8px 14px', fontSize: 12.5 }} onClick={() => mutate()}>
                  {t('Try again')}
                </button>
              </>
            ) : (
              t('Enter an address below to show the code.')
            )}
          </div>
        )}
      </div>

      {link && !expired && (
        <div className="pair-meta">
          <span>{t('Works once · expires in {time}', { time: clock(secondsLeft) })}</span>
          <button className="pair-renew" onClick={() => mutate()}>
            {t('New code')}
          </button>
        </div>
      )}

      {create.error != null && (
        <div style={{ marginTop: 12 }}>
          <ErrorNote error={create.error} />
        </div>
      )}

      <div className="field-label" style={{ marginTop: 18 }}>
        {t('Server address for the phone')}
      </div>
      <input
        className="field-input"
        style={{ fontFamily: 'var(--font-mono)', fontSize: 12.5 }}
        spellCheck={false}
        autoCapitalize="off"
        autoCorrect="off"
        value={address}
        onChange={(e) => setAddress(e.target.value)}
      />
      <div className={target.problem ? 'pair-hint pair-hint-warn' : 'pair-hint'}>
        {target.problem ?? phoneHint(reachOf(target.url))}
      </div>

      <button className="btn-ghost" style={{ width: '100%', marginTop: 20 }} onClick={onClose}>
        {t('Close')}
      </button>
    </Modal>
  )
}
