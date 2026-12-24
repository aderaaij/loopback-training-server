import { Brain, DeviceMobile, Watch } from '@phosphor-icons/react'
import { useState } from 'react'
import { t } from '../lib/language'
import { onApplePhone } from '../lib/phonePairing'
import { useCreatePairingCode } from '../lib/queries'
import type { AuthUser } from '../lib/types'
import { ConnectCoachModal } from './ConnectCoachModal'
import { ConnectGarminWatchModal } from './ConnectGarminWatchModal'
import { ConnectPhoneModal } from './ConnectPhoneModal'

// The two things an athlete connects to their account, one card each with
// the dialog it opens. They are under Settings, and on the page a new account
// lands on (screens/Welcome.tsx), so that page offers exactly what Settings
// does and nothing that could drift from it.

export function PhoneAppCard({ user }: { user: AuthUser }) {
  const [open, setOpen] = useState(false)
  // The request for a code belongs to the card, not to the dialog, and starts
  // on the click that opens it: see the note in ConnectPhoneModal.
  const pairingCode = useCreatePairingCode()

  return (
    <>
      <div className="profile-card">
        <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
          <DeviceMobile size={19} />
        </span>
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Connect the iPhone app')}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t("scan a QR code with the app instead of typing this server's address and your password")}
          </div>
        </div>
        <button
          className="btn-accent"
          style={{ padding: '9px 16px', fontSize: 13 }}
          onClick={() => {
            // A fresh code for each opening; the one before it stops working.
            pairingCode.mutate()
            setOpen(true)
          }}
        >
          {/* A phone cannot scan its own screen: there the dialog leads with a link. */}
          {onApplePhone() ? t('Connect this phone') : t('Show QR code')}
        </button>
      </div>
      {open && (
        <ConnectPhoneModal
          create={pairingCode}
          user={user}
          onClose={() => {
            setOpen(false)
            // The code leaves the page with the dialog.
            pairingCode.reset()
          }}
        />
      )}
    </>
  )
}

/** Only under Settings: most athletes have no Garmin watch, and it is a beta. */
export function GarminWatchCard() {
  const [open, setOpen] = useState(false)

  return (
    <>
      <div className="profile-card">
        <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
          <Watch size={19} />
        </span>
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Connect a Garmin watch')} <span className="t-coach">{t('Beta')}</span>
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t('optional · your planned sessions in the Loopback app on the watch')}
          </div>
        </div>
        <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setOpen(true)}>
          {t('Connect')}
        </button>
      </div>
      {open && <ConnectGarminWatchModal onClose={() => setOpen(false)} />}
    </>
  )
}

export function CoachCard() {
  const [open, setOpen] = useState(false)

  return (
    <>
      <div className="profile-card">
        <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
          <Brain size={19} />
        </span>
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            {t('Connect Claude or another assistant')}
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            {t('an extension for Claude Desktop, ready-to-paste setup for Claude Code, Cursor and VS Code')}
          </div>
        </div>
        <button className="btn-accent" style={{ padding: '9px 16px', fontSize: 13 }} onClick={() => setOpen(true)}>
          {t('Connect')}
        </button>
      </div>
      {open && <ConnectCoachModal onClose={() => setOpen(false)} />}
    </>
  )
}
