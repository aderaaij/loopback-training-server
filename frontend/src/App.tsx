import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Fragment } from 'react'
import type { ReactNode } from 'react'
import { Layout } from './components/Layout'
import { PageHeaderProvider } from './components/PageHeader'
import { AuthProvider, useAuth } from './lib/auth'
import { useLanguage } from './lib/language'
import { Calendar } from './screens/Calendar'
import { Health } from './screens/Health'
import { Join } from './screens/Join'
import { Login } from './screens/Login'
import { Notes } from './screens/Notes'
import { OAuthConsent } from './screens/OAuthConsent'
import { Overview } from './screens/Overview'
import { PlanDetail } from './screens/PlanDetail'
import { Plans } from './screens/Plans'
import { Queue } from './screens/Queue'
import { Settings } from './screens/Settings'
import { System } from './screens/System'
import { Users } from './screens/Users'
import { Welcome } from './screens/Welcome'
import { WorkoutDetail } from './screens/WorkoutDetail'
import { Workouts } from './screens/Workouts'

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

export default function App() {
  // Keyed by the language, so every screen starts over when it changes: t() is
  // a plain function, and nothing else would re-render what was already drawn
  // (lib/language.ts has the reasoning).
  const language = useLanguage()
  return (
    <AuthProvider>
      <PageHeaderProvider>
        <BrowserRouter>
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
                <Route path="/" element={<Overview />} />
                <Route path="/calendar" element={<Calendar />} />
                <Route path="/workouts" element={<Workouts />} />
                <Route path="/workouts/:id" element={<WorkoutDetail />} />
                <Route path="/plans" element={<Plans />} />
                <Route path="/plans/:id" element={<PlanDetail />} />
                <Route path="/notes" element={<Notes />} />
                <Route path="/health" element={<Health />} />
                <Route path="/queue" element={<Queue />} />
                <Route path="/welcome" element={<Welcome />} />
              </Route>
              <Route path="/settings" element={<Settings />} />
              <Route path="/users" element={<Users />} />
              <Route path="/system" element={<System />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </PageHeaderProvider>
    </AuthProvider>
  )
}
