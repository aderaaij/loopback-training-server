import { ArrowRight, ArrowSquareOut, Watch } from '@phosphor-icons/react'
import { useNavigate } from 'react-router-dom'
import { CoachCard, PhoneAppCard } from '../components/ConnectCards'
import { usePageHeader } from '../components/PageHeader'
import { SectionLabel } from '../components/ui'
import { useAuth } from '../lib/auth'
import { APP_SITE } from '../lib/phonePairing'
import { useLiveness } from '../lib/queries'
import '../styles/settings.css'

/**
 * Where a new account lands after accepting an invitation (Join.tsx): the
 * things that connect it to someone's training, in the order they are done.
 * The phone and coach cards are the ones under Settings, so nothing here can
 * only be done here, and the empty Overview and Workouts screens link back.
 */
export function Welcome() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const liveness = useLiveness()

  usePageHeader('Welcome', 'getting set up')

  if (!user) return null
  const first = (user.displayName || user.username).split(/\s+/)[0]
  // A server can switch the coach endpoint off.
  const coach = liveness.data?.mcp !== false

  return (
    <div className="settings-wrap screen">
      <div className="welcome-lead">
        <div className="display welcome-title">Welcome, {first}</div>
        <p>
          Your account is ready. Your training gets here through the iPhone app, and an AI coach can plan with you
          once it is connected. Each step can also be done later, under Settings.
        </p>
      </div>

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>1 · Get the app</SectionLabel>
      </div>
      <div className="profile-card">
        <span className="icon-tile" style={{ width: 36, height: 36, color: 'var(--accent)' }}>
          <Watch size={19} />
        </span>
        <div style={{ flex: 1, minWidth: 160 }}>
          <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
            Loopback for iPhone
          </div>
          <div className="mono-meta" style={{ marginTop: 3 }}>
            sends your workouts and health data here, and puts planned runs on your Apple Watch
          </div>
        </div>
        {/* No referrer: the app's site has no business knowing this server's address. */}
        <a
          className="btn-ghost"
          style={{ padding: '9px 16px', fontSize: 13, textDecoration: 'none' }}
          href={APP_SITE}
          target="_blank"
          rel="noopener noreferrer"
        >
          Get the app
          <ArrowSquareOut size={14} />
        </a>
      </div>

      <div style={{ marginBottom: 12 }}>
        <SectionLabel>2 · Connect your phone</SectionLabel>
      </div>
      <PhoneAppCard user={user} />

      {coach && (
        <>
          <div style={{ marginBottom: 12 }}>
            <SectionLabel>3 · Connect your coach</SectionLabel>
          </div>
          <CoachCard />
        </>
      )}

      <button className="btn-ghost" style={{ padding: '11px 20px', fontSize: 13.5 }} onClick={() => navigate('/')}>
        Go to your dashboard
        <ArrowRight size={15} />
      </button>
    </div>
  )
}
