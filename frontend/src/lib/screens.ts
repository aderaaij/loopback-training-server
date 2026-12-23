import { type ComponentType, lazy } from 'react'
import { authStorage } from './api'
import { loadChunk } from './chunks'
// The styles stay in the first file, in this order. They build on each other,
// and arriving with their screens they would apply in the order of the visit.
import '../styles/layout.css'
import '../styles/screens.css'
import '../styles/workouts.css'
import '../styles/health.css'
import '../styles/login.css'
import '../styles/notes.css'
import '../styles/plans.css'
import '../styles/queue.css'
import '../styles/settings.css'
import '../styles/system.css'

/**
 * The screens, each in a file of its own that is fetched when it is needed.
 *
 * The one a visit starts on is asked for as soon as this file runs, next to the
 * language and not after it. The others an account can open follow once the
 * first is up (`loadRest`, from Layout): moving around then waits for nothing,
 * and a tab left open over an upgrade has its screens already.
 */
function screen(load: () => Promise<ComponentType>) {
  let loading: Promise<ComponentType> | null = null
  const start = () =>
    (loading ??= load().catch((error) => {
      loading = null // asked again the next time
      throw error
    }))
  return {
    Screen: lazy(() => loadChunk(start).then((component) => ({ default: component }))),
    /** Ahead of need, so a failure is nobody's yet. */
    preload: () => void start().catch(() => {}),
  }
}

const login = screen(() => import('../screens/Login').then((m) => m.Login))
const join = screen(() => import('../screens/Join').then((m) => m.Join))
const consent = screen(() => import('../screens/OAuthConsent').then((m) => m.OAuthConsent))
const settings = screen(() => import('../screens/Settings').then((m) => m.Settings))

export const Login = login.Screen
export const Join = join.Screen
export const OAuthConsent = consent.Screen

/** By route. An athlete's screens and an admin's; Settings is in both. */
export const ATHLETE_SCREENS = {
  '/': screen(() => import('../screens/Overview').then((m) => m.Overview)),
  '/calendar': screen(() => import('../screens/Calendar').then((m) => m.Calendar)),
  '/workouts': screen(() => import('../screens/Workouts').then((m) => m.Workouts)),
  '/workouts/:id': screen(() => import('../screens/WorkoutDetail').then((m) => m.WorkoutDetail)),
  '/plans': screen(() => import('../screens/Plans').then((m) => m.Plans)),
  '/plans/:id': screen(() => import('../screens/PlanDetail').then((m) => m.PlanDetail)),
  '/notes': screen(() => import('../screens/Notes').then((m) => m.Notes)),
  '/health': screen(() => import('../screens/Health').then((m) => m.Health)),
  '/queue': screen(() => import('../screens/Queue').then((m) => m.Queue)),
  '/welcome': screen(() => import('../screens/Welcome').then((m) => m.Welcome)),
}
export const ADMIN_SCREENS = {
  '/users': screen(() => import('../screens/Users').then((m) => m.Users)),
  '/system': screen(() => import('../screens/System').then((m) => m.System)),
}
export const SHARED_SCREENS = { '/settings': settings }

/** The screen an address opens. A wrong guess costs one small file. */
function firstScreen(path: string) {
  if (path === '/join') return join
  if (!authStorage.token) return login
  if (path === '/oauth/consent') return consent
  const all: Record<string, ReturnType<typeof screen>> = { ...ATHLETE_SCREENS, ...ADMIN_SCREENS, ...SHARED_SCREENS }
  return all[path] ?? all[path.replace(/^(\/\w+)\/[^/]+$/, '$1/:id')] ?? all['/']
}

firstScreen(window.location.pathname).preload()

export function loadRest(isAdmin: boolean) {
  for (const { preload } of Object.values({ ...(isAdmin ? ADMIN_SCREENS : ATHLETE_SCREENS), ...SHARED_SCREENS })) preload()
  login.preload() // for signing out, or being signed out
}
