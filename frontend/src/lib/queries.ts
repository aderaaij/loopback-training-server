import { type QueryClient, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api } from './api'
import { toDateKey, addDays } from './format'
import { canAsk, canReach } from './reach'
import type {
  AdminTokenRow,
  AdminUserRow,
  AuthEventRow,
  BestEfforts,
  CalendarResponse,
  ChangePasswordResponse,
  CreatedInvite,
  DataCoverage,
  FeedbackItem,
  GarminState,
  HealthMetricsDay,
  Invite,
  InviteCheck,
  RuntimeConfig,
  MeResponse,
  MetricsUsual,
  MintedToken,
  NutritionDay,
  NutritionSummary,
  OAuthConsentRequest,
  OAuthRedirect,
  PairingCode,
  PairingStatus,
  Plan,
  PlanCompleteResponse,
  PlanNote,
  PlanNoteContext,
  PlanScheduleResponse,
  PlanSummary,
  PlanValidateResponse,
  SleepNights,
  TimezoneSetting,
  QueueItem,
  Shoe,
  SystemStatus,
  TimedSample,
  TokenScope,
  TrainingLoad,
  WorkoutContext,
  WorkoutFuel,
  WorkoutListItem,
  WorkoutRead,
  WorkoutSplit,
  WorkoutSteps,
  WorkoutSummaryRow,
} from './types'

// ── auth ──

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => api.get<MeResponse>('/api/auth/me'),
  })
}

export function useTimezone(enabled = true) {
  return useQuery({
    queryKey: ['timezone'],
    queryFn: () => api.get<TimezoneSetting>('/api/me/timezone'),
    enabled,
  })
}

export function useSetTimezone() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (timezone: string | null) => api.put<TimezoneSetting>('/api/me/timezone', { timezone }),
    // The server works out every day from this, so anything already fetched
    // (calendar, plan progress, summaries) may now sit on other days.
    onSuccess: () => qc.invalidateQueries(),
  })
}

export function useGarmin() {
  const qc = useQueryClient()
  return useQuery({
    queryKey: ['garmin'],
    queryFn: async () => {
      const before = qc.getQueryData<GarminState>(['garmin'])
      const state = await api.get<GarminState>('/api/me/garmin')
      if (before && state.workoutsAdded !== before.workoutsAdded) refreshWorkouts(qc)
      if (state.health && before?.syncing && !state.syncing) {
        for (const key of ['health-metrics', 'nutrition', 'nutrition-summary', 'data-coverage']) {
          void qc.invalidateQueries({ queryKey: [key] })
        }
      }
      return state
    },
    refetchInterval: (query) => (query.state.data?.syncing ? 5000 : false),
  })
}

export function useConnectGarmin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { apiKey: string; days: number | null }) => api.put<GarminState>('/api/me/garmin', body),
    onSuccess: (state) => qc.setQueryData(['garmin'], state),
  })
}

export function useSyncGarmin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<GarminState>('/api/me/garmin/sync'),
    onSuccess: (state) => qc.setQueryData(['garmin'], state),
  })
}

export function useGarminHealth() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (health: boolean) => api.patch<GarminState>('/api/me/garmin', { health }),
    onSuccess: (state) => qc.setQueryData(['garmin'], state),
  })
}

export function useDisconnectGarmin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete('/api/me/garmin'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['garmin'] }),
  })
}

export function useDataCoverage() {
  return useQuery({
    queryKey: ['data-coverage'],
    queryFn: () => api.get<DataCoverage>('/api/me/data-coverage'),
  })
}

export function useRevokeToken() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (tokenId: string) => api.delete(`/api/auth/tokens/${tokenId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['me'] }),
  })
}

export function useChangePassword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { currentPassword: string; newPassword: string }) =>
      api.post<ChangePasswordResponse>('/api/auth/password', body),
    // The other sessions are signed out; Settings lists them.
    onSuccess: () => qc.invalidateQueries({ queryKey: ['me'] }),
  })
}

export function useMintToken() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { name: string; expiresAt?: string; scope?: TokenScope }) =>
      api.post<MintedToken>('/api/auth/tokens', body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['me'] }),
  })
}

// ── connecting the phone app with a QR code ──

export function useCreatePairingCode() {
  return useMutation({
    mutationFn: () => api.post<PairingCode>('/api/auth/pairing'),
  })
}

/**
 * What became of a code, asked every two seconds for as long as it is still
 * waiting. A 404 means the code is gone (a newer one replaced it), which the
 * caller shows as expired. Any other failure is a hiccup and the asking goes
 * on: the code on screen still works, and the phone may be about to use it.
 */
export function usePairingStatus(id: string | undefined) {
  return useQuery({
    queryKey: ['pairing', id],
    queryFn: () => api.get<PairingStatus>(`/api/auth/pairing/${encodeURIComponent(id ?? '')}`),
    enabled: id != null,
    staleTime: 0,
    gcTime: 0,
    refetchInterval: (query) => {
      const error = query.state.error
      if (error instanceof ApiError && error.status === 404) return false
      return (query.state.data?.status ?? 'waiting') === 'waiting' ? 2000 : false
    },
  })
}

// ── invitation links (backend/app/invites.py) ──

export function useAdminInvites(enabled: boolean) {
  return useQuery({
    queryKey: ['admin-invites'],
    queryFn: () => api.get<Invite[]>('/api/admin/invites'),
    enabled,
  })
}

export function useCreateInvite() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { displayName?: string }) => api.post<CreatedInvite>('/api/admin/invites', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-invites'] })
      qc.invalidateQueries({ queryKey: ['auth-events'] })
    },
  })
}

export function useWithdrawInvite() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/admin/invites/${encodeURIComponent(id)}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-invites'] })
      qc.invalidateQueries({ queryKey: ['auth-events'] })
    },
  })
}

/**
 * The page behind an invitation link asking whether its code is still good
 * and who it is from. Asked once: the answer does not change while the page
 * is open, and each asking counts against a rate limit. Sent without this
 * browser's token, since whoever opens the link has no account yet.
 */
export function useInviteCheck(code: string | null) {
  return useQuery({
    queryKey: ['invite-check', code],
    queryFn: () => api.post<InviteCheck>('/api/auth/invite/check', { code }, { auth: false }),
    enabled: code != null,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    staleTime: Infinity,
    // The code is part of the key: it is not kept once the page is left.
    gcTime: 0,
    // Not account data, so a sign-out leaves it alone (forgetAccountData in
    // auth.tsx). Accepting signs the earlier session out with this page still
    // open; dropped then, the query would ask again about a code that was
    // just used, and the server would record a refused code.
    meta: { sessionless: true },
  })
}

// ── OAuth approval page ──

// The id in these two comes straight from the page's address, which whoever
// sent the link wrote. Encoded, so it stays one path segment and cannot aim
// these calls at some other endpoint.
export function useOAuthRequest(id: string | null) {
  return useQuery({
    queryKey: ['oauth-request', id],
    queryFn: () => api.get<OAuthConsentRequest>(`/api/oauth/requests/${encodeURIComponent(id ?? '')}`),
    enabled: id != null,
    // A request is answered once and then gone; asking again only turns the
    // page into an error while the browser is on its way out.
    retry: false,
    refetchOnWindowFocus: false,
    staleTime: Infinity,
  })
}

export function useAnswerOAuthRequest(id: string | null) {
  return useMutation({
    mutationFn: (decision: 'approve' | 'deny') =>
      api.post<OAuthRedirect>(`/api/oauth/requests/${encodeURIComponent(id ?? '')}/${decision}`),
  })
}

// ── admin users ──

export function useAdminUsers(enabled: boolean) {
  return useQuery({
    queryKey: ['admin-users'],
    queryFn: () => api.get<AdminUserRow[]>('/api/admin/users'),
    enabled,
  })
}

/**
 * What the admin's screens show of an account, after anything was done to one.
 * A new password and a deactivation revoke its tokens, an admin's waiting
 * invitations go with either and with a deletion, and each is an event.
 */
function accountsChanged(qc: QueryClient) {
  return Promise.all(
    ['admin-users', 'admin-user-tokens', 'admin-invites', 'auth-events'].map((key) =>
      qc.invalidateQueries({ queryKey: [key] }),
    ),
  )
}

export function useCreateUser() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { username: string; password: string; displayName?: string; role?: string }) =>
      api.post<AdminUserRow>('/api/admin/users', body),
    onSuccess: () => accountsChanged(qc),
  })
}

export function useResetUserPassword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, password }: { id: string; password: string }) =>
      api.post(`/api/admin/users/${id}/password`, { password }),
    onSuccess: () => accountsChanged(qc),
  })
}

export function useSetUserActive() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      api.patch<AdminUserRow>(`/api/admin/users/${id}`, { isActive }),
    onSuccess: () => accountsChanged(qc),
  })
}

/** Removes a deactivated account for good, with everything stored for it. */
export function useDeleteUser() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/admin/users/${id}`),
    onSuccess: (_data, id) => {
      qc.removeQueries({ queryKey: ['admin-user-tokens', id] })
      return accountsChanged(qc)
    },
  })
}

export function useAdminUserTokens(userId: string | null) {
  return useQuery({
    queryKey: ['admin-user-tokens', userId],
    queryFn: () => api.get<AdminTokenRow[]>(`/api/admin/users/${userId}/tokens`),
    enabled: userId != null,
  })
}

export function useAdminRevokeToken() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ userId, tokenId }: { userId: string; tokenId: string }) =>
      api.delete(`/api/admin/users/${userId}/tokens/${tokenId}`),
    onSuccess: (_data, { userId }) => {
      qc.invalidateQueries({ queryKey: ['admin-user-tokens', userId] })
      qc.invalidateQueries({ queryKey: ['admin-users'] })
      qc.invalidateQueries({ queryKey: ['auth-events'] })
    },
  })
}

export function useAuthEvents(enabled: boolean, limit = 50) {
  return useQuery({
    queryKey: ['auth-events', limit],
    queryFn: () => api.get<AuthEventRow[]>('/api/admin/events', { limit }),
    enabled,
    refetchInterval: 60_000,
  })
}

export function useSystemStatus(enabled: boolean) {
  return useQuery({
    queryKey: ['system-status'],
    queryFn: () => api.get<SystemStatus>('/api/admin/system'),
    enabled,
    refetchInterval: 60_000,
  })
}

export function useBackupNow() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<NonNullable<SystemStatus['backup']>>('/api/admin/backup'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['system-status'] }),
  })
}

// Server-side runtime settings (route-map tiles etc.); static per deploy.
export function useRuntimeConfig() {
  return useQuery({
    queryKey: ['runtime-config'],
    queryFn: () => api.get<RuntimeConfig>('/api/config'),
    staleTime: Infinity,
    gcTime: Infinity,
  })
}

// Whether this browser gets an answer from another address of the server:
// undefined while asking, and for an address it is not allowed to ask.
export function useCanReach(origin: string | null) {
  return useQuery({
    queryKey: ['can-reach', origin],
    queryFn: () => canReach(origin ?? ''),
    enabled: origin != null && canAsk(origin),
    // Asked again each time: access to an address is what someone goes off to fix.
    staleTime: 0,
    gcTime: 0,
    retry: false,
  })
}

// ── calendar ──

export function useCalendar(from: string, to: string) {
  return useQuery({
    queryKey: ['calendar', from, to],
    queryFn: () => api.get<CalendarResponse>('/api/schedule/calendar', { from, to }),
  })
}

export function useUpcoming() {
  const from = toDateKey(new Date())
  const to = toDateKey(addDays(new Date(), 28))
  return useCalendar(from, to)
}

// ── workouts ──

export interface WorkoutFilters {
  activity_type?: string
  start_after?: string
  start_before?: string
  limit?: number
  offset?: number
}

export function useWorkouts(filters: WorkoutFilters) {
  return useQuery({
    queryKey: ['workouts', filters],
    queryFn: () => api.get<WorkoutListItem[]>('/api/workouts', { ...filters }),
  })
}

const WORKOUT_PAGE = 50

/** Offset-paginated "load more" — the API returns bare arrays with no total. */
export function useInfiniteWorkouts(activityType?: string) {
  return useInfiniteQuery({
    queryKey: ['workouts-infinite', activityType ?? 'all'],
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      api.get<WorkoutListItem[]>('/api/workouts', {
        activity_type: activityType,
        limit: WORKOUT_PAGE,
        offset: pageParam,
      }),
    getNextPageParam: (lastPage, pages) =>
      lastPage.length < WORKOUT_PAGE ? undefined : pages.length * WORKOUT_PAGE,
  })
}

export function useWorkout(id: string | undefined) {
  return useQuery({
    queryKey: ['workout', id],
    queryFn: () => api.get<WorkoutRead>(`/api/workouts/${id}`),
    enabled: !!id,
  })
}

export function useWorkoutContext(id: string | undefined) {
  return useQuery({
    queryKey: ['workout', id, 'context'],
    queryFn: () => api.get<WorkoutContext>(`/api/workouts/${id}/context`),
    enabled: !!id,
  })
}

/** The steps of a structured session, planned against run. */
export function useWorkoutSteps(id: string | undefined) {
  return useQuery({
    queryKey: ['workout', id, 'steps'],
    queryFn: () => api.get<WorkoutSteps>(`/api/workouts/${id}/steps`),
    enabled: !!id,
  })
}

/** Takes the coach's analysis off a workout. The athlete's to do; the coach
 *  only writes and replaces one. */
export function useRemoveWorkoutAnalysis() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/workouts/${id}/analysis`),
    onSuccess: (_data, id) => {
      // The context holds the text, the rows the mark that there is one.
      qc.invalidateQueries({ queryKey: ['workout', id] })
      qc.invalidateQueries({ queryKey: ['workouts'] })
      qc.invalidateQueries({ queryKey: ['workouts-infinite'] })
    },
  })
}

export function useWorkoutSplits(id: string | undefined) {
  return useQuery({
    queryKey: ['workout', id, 'splits'],
    queryFn: () => api.get<WorkoutSplit[]>(`/api/workouts/${id}/splits`),
    enabled: !!id,
  })
}

export function useWorkoutHeartRate(id: string | undefined) {
  return useQuery({
    queryKey: ['workout', id, 'heartrate'],
    queryFn: () => api.get<TimedSample[]>(`/api/workouts/${id}/heartrate`),
    enabled: !!id,
  })
}

export function useWorkoutSummary(period: 'week' | 'month' | 'year') {
  return useQuery({
    queryKey: ['workout-summary', period],
    queryFn: () => api.get<WorkoutSummaryRow[]>('/api/workouts/summary', { period }),
  })
}

/** The athlete's pairs of shoes, retired ones included. */
export function useShoes(enabled: boolean) {
  return useQuery({
    queryKey: ['shoes'],
    queryFn: () => api.get<Shoe[]>('/api/shoes'),
    enabled,
  })
}

/** What was drunk and eaten on a workout. */
export function useWorkoutFuel(id: string) {
  return useQuery({
    queryKey: ['workout', id, 'fuel'],
    queryFn: () => api.get<WorkoutFuel>(`/api/workouts/${id}/fuel`),
  })
}

/** Fastest 1 km to marathon, all-time and over the last `days` days. Keyed under 'workouts' so deleting a workout refreshes it. */
export function useBestEfforts(days: number) {
  return useQuery({
    queryKey: ['workouts', 'best-efforts', days],
    queryFn: () => api.get<BestEfforts>('/api/workouts/best-efforts', { days }),
  })
}

/** Training load per week, and the last 7 days against the usual week. */
export function useTrainingLoad(weeks = 12) {
  return useQuery({
    // Under 'workouts', so deleting a workout refetches it too.
    queryKey: ['workouts', 'load', weeks],
    queryFn: () =>
      api.get<TrainingLoad>('/api/workouts/load', {
        weeks,
        // The chart needs weeks, not days: leave the daily series out.
        daily: false,
        // A workout belongs to the athlete's local day, not the UTC one.
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
  })
}

/** For when workouts came or went: the list, its totals, and what a workout
 *  counts for elsewhere (a session on the calendar, a plan's progress, a week
 *  of training). */
export function refreshWorkouts(qc: QueryClient) {
  for (const key of ['workouts', 'workouts-infinite', 'workout-summary', 'calendar', 'plans', 'plan', 'nutrition-summary']) {
    qc.invalidateQueries({ queryKey: [key] })
  }
}

export function useDeleteWorkout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/workouts/${id}`),
    onSuccess: () => refreshWorkouts(qc),
  })
}

// ── plans ──

export function usePlans(status?: string) {
  return useQuery({
    queryKey: ['plans', status ?? 'all'],
    queryFn: () => api.get<Plan[]>('/api/plans', status ? { status } : undefined),
  })
}

export function usePlan(id: string | undefined) {
  return useQuery({
    queryKey: ['plan', id],
    queryFn: () => api.get<Plan>(`/api/plans/${id}`),
    enabled: !!id,
  })
}

/** How a finished plan went, with the coach's review of it. */
export function usePlanSummary(id: string) {
  return useQuery({
    queryKey: ['plan', id, 'summary'],
    queryFn: () => api.get<PlanSummary>(`/api/plans/${id}/summary`),
  })
}

/** Takes the coach's review off a plan. The athlete's to do; the coach only
 *  writes and replaces one. */
export function useRemovePlanReview() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/plans/${id}/review`),
    onSuccess: (_data, id) => qc.invalidateQueries({ queryKey: ['plan', id] }),
  })
}

export function usePlanSchedule(id: string | undefined) {
  return useQuery({
    queryKey: ['plan', id, 'schedule'],
    queryFn: () => api.get<PlanScheduleResponse>(`/api/plans/${id}/schedule`),
    enabled: !!id,
  })
}

/**
 * Deterministic schedule-soundness check (POST, but a pure read — the server
 * computes warnings from the queue + workout history and stores nothing).
 * Only meaningful for active plans, so callers gate `enabled` on status.
 */
export function usePlanValidation(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ['plan', id, 'validation'],
    queryFn: () => api.post<PlanValidateResponse>(`/api/plans/${id}/validate`),
    enabled: !!id && enabled,
  })
}

export function useCompletePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, feedback, rating }: { id: string; feedback?: string; rating?: number }) =>
      api.post<PlanCompleteResponse>(`/api/plans/${id}/complete`, {
        feedback: feedback || null,
        rating: rating ?? null,
      }),
    onSuccess: (_, { id }) => {
      qc.invalidateQueries({ queryKey: ['plans'] })
      qc.invalidateQueries({ queryKey: ['plan', id] })
      qc.invalidateQueries({ queryKey: ['plan-notes'] })
      qc.invalidateQueries({ queryKey: ['plan-notes-context'] })
      qc.invalidateQueries({ queryKey: ['calendar'] })
    },
  })
}

export function usePlanWorkouts(id: string | undefined) {
  return useQuery({
    queryKey: ['plan', id, 'workouts'],
    queryFn: () => api.get<QueueItem[]>(`/api/plans/${id}/workouts`),
    enabled: !!id,
  })
}

// ── plan notes ──

export function usePlanNotes(opts: { kind?: string; includeExpired?: boolean }) {
  return useQuery({
    queryKey: ['plan-notes', opts],
    queryFn: () =>
      api.get<PlanNote[]>('/api/plan-notes', {
        kind: opts.kind,
        include_expired: opts.includeExpired ? 'true' : undefined,
        limit: 200,
      }),
  })
}

export function useNoteContext() {
  return useQuery({
    queryKey: ['plan-notes-context'],
    queryFn: () => api.get<PlanNoteContext>('/api/plan-notes/context'),
  })
}

export interface NotePatch {
  kind?: string
  summary?: string
  body?: string | null
  importance?: number
  expiresAt?: string | null
}

export function useUpdateNote() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: NotePatch }) =>
      api.patch<PlanNote>(`/api/plan-notes/${id}`, patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['plan-notes'] })
      qc.invalidateQueries({ queryKey: ['plan-notes-context'] })
    },
  })
}

export function useDeleteNote() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/plan-notes/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['plan-notes'] })
      qc.invalidateQueries({ queryKey: ['plan-notes-context'] })
    },
  })
}

// ── health metrics ──

export function useHealthMetrics(startDate: string, endDate?: string) {
  return useQuery({
    queryKey: ['health-metrics', startDate, endDate],
    queryFn: () =>
      api.get<HealthMetricsDay[]>('/api/health/metrics', {
        start_date: startDate,
        end_date: endDate,
      }),
  })
}

/** Each daily metric's last 7 complete days against the 28 before them. */
export function useMetricsUsual() {
  return useQuery({
    queryKey: ['health-metrics', 'usual'],
    queryFn: () =>
      api.get<MetricsUsual>('/api/health/metrics/usual', {
        // Decides what today is, and with it which days are complete.
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
  })
}

/**
 * When the athlete slept. The clock times are in the zone set on their
 * account; this browser's stands in only when none is, so the nights of an
 * athlete looking at this on a trip do not all move with the laptop.
 */
export function useSleepNights(startDate: string) {
  const zone = useTimezone()
  const own = zone.data?.timezone
  return useQuery({
    queryKey: ['health-metrics', 'sleep-nights', startDate, own ?? null],
    queryFn: () =>
      api.get<SleepNights>('/api/health/sleep/nights', {
        start_date: startDate,
        timezone: own ? undefined : Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
    enabled: zone.isFetched,
  })
}

// ── nutrition ──

export function useNutrition(startDate: string, endDate?: string) {
  return useQuery({
    queryKey: ['nutrition', startDate, endDate],
    queryFn: () =>
      api.get<NutritionDay[]>('/api/nutrition', {
        start_date: startDate,
        end_date: endDate,
      }),
  })
}

export function useNutritionSummary(startDate: string, period: 'week' | 'month' = 'week') {
  return useQuery({
    queryKey: ['nutrition-summary', startDate, period],
    queryFn: () =>
      api.get<NutritionSummary>('/api/nutrition/summary', {
        start_date: startDate,
        period,
        // Attribute workouts to the athlete's local day, not UTC.
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
  })
}

// ── queue ──

export function useQueue(status?: string, limit = 100, enabled = true) {
  return useQuery({
    queryKey: ['queue', status ?? 'all', limit],
    queryFn: () => api.get<QueueItem[]>('/api/queue', { status, limit }),
    enabled,
  })
}

export function useDeleteQueueItem() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/queue/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['queue'] })
      qc.invalidateQueries({ queryKey: ['calendar'] })
      // Its plan lists it, counts it and checks the schedule with it.
      qc.invalidateQueries({ queryKey: ['plan'] })
      qc.invalidateQueries({ queryKey: ['plans'] })
    },
  })
}

// ── feedback ──

export function useFeedback() {
  return useQuery({
    queryKey: ['feedback'],
    queryFn: () => api.get<FeedbackItem[]>('/api/workouts/feedback', { limit: 50 }),
  })
}

/**
 * There is no PATCH for feedback; the POST is an idempotent per-workout
 * upsert, so acknowledging = re-posting the row with acknowledgedAt set.
 */
export function useAcknowledgeFeedback() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (item: FeedbackItem) =>
      api.post('/api/workouts/feedback', {
        id: item.id,
        workoutId: item.workoutId,
        workoutName: item.workoutName,
        scheduledDate: item.scheduledDate,
        detectedAt: item.detectedAt,
        acknowledgedAt: new Date().toISOString(),
        reason: item.reason,
        reasonNote: item.reasonNote,
        action: item.action,
        newDate: item.newDate,
        dismissed: item.dismissed,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['feedback'] }),
  })
}

// ── liveness ──

export interface Liveness {
  service: string
  database: string
  // Absent on servers older than the flag; treat that as "enabled".
  mcp?: boolean
}

/** The unauthenticated health probe, shared by the sidebar status dot and Settings. */
export function useLiveness() {
  return useQuery({
    queryKey: ['liveness'],
    queryFn: () => api.get<Liveness>('/api/health'),
    refetchInterval: 60_000,
    retry: false,
  })
}
