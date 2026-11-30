import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, authStorage, setUnauthorizedHandler } from './api'
import type { AuthUser, LoginResponse } from './types'
import { clearUnits, syncUnits } from './units'
import { clearWeekStart, syncWeekStart } from './weekStart'

interface AuthState {
  user: AuthUser | null
  tokenId: string | null
  login: (username: string, password: string) => Promise<void>
  /** Store an already-minted session (e.g. the first-run setup response). */
  adoptSession: (res: LoginResponse) => void
  logout: () => Promise<void>
  /** Clear local state without calling the API (used on 401). */
  reset: () => void
}

const AuthContext = createContext<AuthState | null>(null)

/** What tells one session from another: whose it is, and which token it holds. */
const keyOf = (user: AuthUser | null, tokenId: string | null) => (user ? `${user.id}:${tokenId}` : null)

/**
 * The session in localStorage, or null when there is none, or one is still
 * being written: `authStorage.save` writes the user last.
 */
function storedSession(): { user: AuthUser; tokenId: string | null } | null {
  const user = authStorage.token ? authStorage.getUser<AuthUser>() : null
  return user ? { user, tokenId: authStorage.tokenId } : null
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() =>
    authStorage.token ? authStorage.getUser<AuthUser>() : null,
  )
  const [tokenId, setTokenId] = useState<string | null>(() => authStorage.tokenId)
  const queryClient = useQueryClient()

  // Everything fetched with a session's token is that account's, and none of
  // it may outlive the session: whoever signs in next in this browser would
  // be shown it (Settings named the previous account, the Overview showed
  // their training) until each query happened to refetch. Removing a query
  // also drops a request still on its way, so a late answer cannot bring the
  // data back. A query asked without a token says so (`meta.sessionless`,
  // see useInviteCheck) and is kept: its page stays on screen through a
  // sign-out and would ask again.
  const forgetAccountData = useCallback(() => {
    queryClient.removeQueries({ predicate: (query) => query.meta?.sessionless !== true })
    queryClient.getMutationCache().clear()
  }, [queryClient])

  // The session this tab is showing. Kept beside the state because the
  // `storage` listener below compares against it before React has rendered:
  // one sign-in in another tab arrives here as three events, and handling it
  // twice would drop the queries of screens that have just started loading.
  const shown = useRef(keyOf(user, tokenId))

  /** Every change of session goes through here, so the data never outlives it. */
  const show = useCallback(
    (nextUser: AuthUser | null, nextTokenId: string | null) => {
      forgetAccountData()
      shown.current = keyOf(nextUser, nextTokenId)
      setUser(nextUser)
      setTokenId(nextTokenId)
    },
    [forgetAccountData],
  )

  const reset = useCallback(() => {
    authStorage.clear()
    clearUnits()
    clearWeekStart()
    show(null, null)
  }, [show])

  // localStorage holds one session for every tab of this browser, and each
  // request reads its token from there. So when another tab signs out, or in
  // as someone else, this tab is already acting as whoever that tab left
  // behind, and has to show it: otherwise it names one account over the
  // other's data. Only what this tab holds in memory changes here. Storage is
  // the other tab's to write: a clear from this side, arriving late, would
  // wipe the session that tab has just started.
  useEffect(() => {
    function onStorage(e: StorageEvent) {
      if (!authStorage.isSessionKey(e.key)) return
      const session = storedSession()
      const nextUser = session?.user ?? null
      const nextTokenId = session?.tokenId ?? null
      if (keyOf(nextUser, nextTokenId) === shown.current) return
      show(nextUser, nextTokenId)
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [show])

  // Units and week start belong to the account: fetch them whenever a session
  // appears, on page load or after login.
  const userId = user?.id
  useEffect(() => {
    if (!userId) return
    void syncUnits()
    void syncWeekStart()
  }, [userId])

  useEffect(() => {
    setUnauthorizedHandler(reset)
  }, [reset])

  const adoptSession = useCallback(
    (res: LoginResponse) => {
      authStorage.save(res.token, res.tokenId, res.user)
      show(res.user, res.tokenId)
    },
    [show],
  )

  const login = useCallback(
    async (username: string, password: string) => {
      const res = await api.post<LoginResponse>(
        '/api/auth/login',
        { username, password, deviceName: 'Web dashboard' },
        { auth: false },
      )
      adoptSession(res)
    },
    [adoptSession],
  )

  const logout = useCallback(async () => {
    const id = authStorage.tokenId
    try {
      if (id) await api.delete(`/api/auth/tokens/${id}`)
    } catch {
      // Token already dead server-side — local cleanup below is what matters.
    }
    reset()
  }, [reset])

  const value = useMemo(
    () => ({ user, tokenId, login, adoptSession, logout, reset }),
    [user, tokenId, login, adoptSession, logout, reset],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside AuthProvider')
  return ctx
}
