import {
  Bell,
  Brain,
  CalendarDots,
  CaretLeft,
  Eye,
  FlagBanner,
  Heartbeat,
  HardDrives,
  List,
  PersonSimpleRun,
  SignOut,
  SquaresFour,
  UsersThree,
  Watch,
} from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { Suspense, useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { t } from '../lib/language'
import { useLiveness, useQueue } from '../lib/queries'
import { loadRest } from '../lib/screens'
import { ChunkBoundary } from './ChunkBoundary'
import { LogoMark } from './LogoMark'
import { usePageHeaderValue } from './PageHeader'
import { Loading } from './ui'
import '../styles/layout.css'

// Functions, called while rendering: a label built when the file loads would keep the language it loaded in.
const nav = (): { to: string; label: string; icon: Icon }[] => [
  { to: '/', label: t('Overview'), icon: SquaresFour },
  { to: '/calendar', label: t('Calendar'), icon: CalendarDots },
  { to: '/workouts', label: t('Workouts'), icon: PersonSimpleRun },
  { to: '/plans', label: t('Plans'), icon: FlagBanner },
  { to: '/notes', label: t('Notes'), icon: Brain },
  { to: '/health', label: t('Health'), icon: Heartbeat },
  { to: '/queue', label: t('Queue'), icon: Watch },
]

// Admins manage accounts, they aren't athletes — no workout data behind the athlete screens.
const adminNav = (): { to: string; label: string; icon: Icon }[] => [
  { to: '/users', label: t('Users'), icon: UsersThree },
  { to: '/system', label: t('System'), icon: HardDrives },
]

export function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const header = usePageHeaderValue()
  const [drawerOpen, setDrawerOpen] = useState(false)

  const isAdmin = user?.role === 'admin'

  // After the first screen has its data under way, not in competition with it.
  useEffect(() => {
    const timer = setTimeout(() => loadRest(isAdmin), 2000)
    return () => clearTimeout(timer)
  }, [isAdmin])

  const pending = useQueue('pending', 100, !isAdmin)
  const pendingCount = pending.data?.length ?? 0

  const health = useLiveness()
  const online = health.isSuccess && health.data.database === 'ok'
  const probing = health.isPending

  const initial = (user?.displayName || user?.username || '?').charAt(0).toUpperCase()

  return (
    <div className="app-frame">
      {drawerOpen && <div className="sidebar-scrim" onClick={() => setDrawerOpen(false)} />}
      <aside className={`sidebar${drawerOpen ? ' open' : ''}`}>
        <div className="sidebar-logo">
          <LogoMark />
          <span className="logo-name">Loopback</span>
        </div>

        <nav className="sidebar-nav">
          {(isAdmin ? adminNav() : nav()).map(({ to, label, icon: IconCmp }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              onClick={() => setDrawerOpen(false)}
            >
              <IconCmp size={19} />
              <span className="nav-label">{label}</span>
              {to === '/queue' && pendingCount > 0 && <span className="nav-badge">{pendingCount}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="server-chip">
            <span className={`dot ${probing ? 'idle' : online ? 'ok' : 'err'}`} />
            <span className="server-name">
              {window.location.hostname.split('.')[0]} · {probing ? t('checking…') : online ? t('online') : t('unreachable')}
            </span>
          </div>
          <div className="sidebar-user">
            <button
              style={{ display: 'flex', alignItems: 'center', gap: 10, flex: 1, minWidth: 0 }}
              title={t('Settings')}
              onClick={() => {
                setDrawerOpen(false)
                navigate('/settings')
              }}
            >
              <span className="avatar">{initial}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div className="u-name">{user?.displayName || user?.username}</div>
                <div className="u-role">{user?.role === 'admin' ? t('Admin') : user?.readOnly ? t('Read-only') : t('Member')}</div>
              </div>
            </button>
            <button className="signout" title={t('Log out')} onClick={() => void logout()}>
              <SignOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      <div className="main-col">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-btn" aria-label={t('Menu')} onClick={() => setDrawerOpen(true)}>
              <List size={18} weight="bold" />
            </button>
            {header.backTo && (
              <button className="back-btn" aria-label={t('Back')} onClick={() => navigate(header.backTo!)}>
                <CaretLeft size={17} weight="bold" />
              </button>
            )}
            <div style={{ minWidth: 0 }}>
              <div className="page-title">{header.title}</div>
              {header.subtitle && <div className="page-subtitle">{header.subtitle}</div>}
            </div>
          </div>
          {!isAdmin && (
            <button className="bell-btn" aria-label={t('Attention items')} onClick={() => navigate('/queue')}>
              <Bell size={18} />
              {pendingCount > 0 && <span className="bell-dot" />}
            </button>
          )}
        </header>

        {user?.readOnly && (
          <div className="readonly-banner" role="status">
            <Eye size={16} weight="bold" />
            <span>
              <strong>{t('This account is read-only.')}</strong>{' '}
              {t('Look round freely: nothing you change here is saved.')}
            </span>
          </div>
        )}

        <div className="scroll-region">
          <div className="page-pad">
            <ChunkBoundary resetKey={pathname}>
              <Suspense fallback={<Loading />}>
                <Outlet />
              </Suspense>
            </ChunkBoundary>
          </div>
        </div>
      </div>
    </div>
  )
}
