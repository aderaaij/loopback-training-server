import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Fragment, Suspense } from 'react'
import type { ComponentType, ReactNode } from 'react'
import { ChunkBoundary } from './components/ChunkBoundary'
import { Layout } from './components/Layout'
import { PageHeaderProvider } from './components/PageHeader'
import { AuthProvider, useAuth } from './lib/auth'
import { useLanguage } from './lib/language'
import { ADMIN_SCREENS, ATHLETE_SCREENS, Join, Login, OAuthConsent, SHARED_SCREENS } from './lib/screens'

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, tokenId } = useAuth()
  const location = useLocation()
  // Where they were headed goes along, so signing in lands them there. It
  // matters for the page an assistant sends them to (/oauth/consent), whose
  // address carries the request they came to answer.
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  // Keyed by the session, so the screens start over when it changes under
  // them: another tab signing in as someone else switches this one too (the
  // `storage` listener in auth.tsx), and a screen left mounted would go on
  // showing what it loaded for the account before.
  return <Fragment key={`${user.id}:${tokenId}`}>{children}</Fragment>
}

/** Admins manage accounts, they aren't athletes — athlete screens have no data for them. */
function AthleteOnly() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <Navigate to="/users" replace />
  return <Outlet />
}

function routesOf(screens: Record<string, { Screen: ComponentType }>) {
  return Object.entries(screens).map(([path, { Screen }]) => <Route key={path} path={path} element={<Screen />} />)
}

export default function App() {
  // Keyed by the language, so every screen starts over when it changes: t() is
  // a plain function, and nothing else would re-render what was already drawn
  // (lib/language.ts has the reasoning).
  const language = useLanguage()
  return (
    <AuthProvider>
      <PageHeaderProvider>
        <BrowserRouter>
          {/* For the pages outside the layout; the layout has its own around the screens. */}
          <ChunkBoundary>
            <Suspense fallback={null}>
              <Routes key={language}>
                <Route path="/login" element={<Login />} />
                {/* The page behind an invitation link: whoever opens it has no account yet. */}
                <Route path="/join" element={<Join />} />
                <Route
                  path="/oauth/consent"
                  element={
                    <RequireAuth>
                      <OAuthConsent />
                    </RequireAuth>
                  }
                />
                <Route
                  element={
                    <RequireAuth>
                      <Layout />
                    </RequireAuth>
                  }
                >
                  <Route element={<AthleteOnly />}>
                    {routesOf(ATHLETE_SCREENS)}
                  </Route>
                  {routesOf(SHARED_SCREENS)}
                  {routesOf(ADMIN_SCREENS)}
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Route>
              </Routes>
            </Suspense>
          </ChunkBoundary>
        </BrowserRouter>
      </PageHeaderProvider>
    </AuthProvider>
  )
}
