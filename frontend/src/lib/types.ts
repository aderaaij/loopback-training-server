/**
 * Wire types for the training-api backend.
 *
 * Casing is intentionally inconsistent per resource — it mirrors the actual
 * FastAPI serialization (only auth, feedback, calendar and parts of
 * plan-notes/plan-schedule use camelCase aliases; the rest is snake_case).
 * Do not "fix" the casing here without changing the backend.
 */

// ── auth (camelCase) ──

export interface AuthUser {
  id: string
  username: string
  displayName: string
  role: 'admin' | 'user' | (string & {})
  /** The account can be looked at and not changed: the server refuses every
   *  write with a 403. Absent on a session stored before the server had it. */
  readOnly?: boolean
}

export interface LoginResponse {
  token: string
  tokenId: string
  user: AuthUser
}

/** GET /api/auth/setup — true while no admin account has a password (fresh install). */
export interface SetupStatus {
  required: boolean
}

export interface ApiTokenInfo {
  id: string
  name: string
  createdAt: string
  lastUsedAt: string | null
  /** Last client User-Agent seen on this token (e.g. "Loopback-iOS/1.0"). */
  lastUserAgent: string | null
  expiresAt: string | null
  /**
   * 'coach' is a token for an AI assistant: the server lets it do what the
   * coach's tools do and nothing else. 'full' is the athlete (this dashboard,
   * the phone, a script of their own). 'watch' is the app on a Garmin watch,
   * which can read the coming sessions only.
   */
  scope: TokenScope
}

export type TokenScope = 'full' | 'coach' | 'watch'

export interface MeResponse {
  user: AuthUser
  tokens: ApiTokenInfo[]
}

/** `/api/me/timezone` (camelCase). The zone the athlete's days are counted
 *  in, as an IANA name; null = never set, which the server reads as UTC. */
export interface TimezoneSetting {
  timezone: string | null
  updatedAt: string | null
  /** Today's date in that zone. */
  today: string
}

/** `/api/me/garmin` (camelCase). The key itself is in no answer. */
export interface GarminState {
  connected: boolean
  /** Whether health data comes from Garmin too, and not only workouts. */
  health: boolean
  /** Still bringing in the past, or about to look. */
  syncing: boolean
  /** key_refused stops the sync until there is a new key; the others pass. */
  problem: 'key_refused' | 'busy' | 'unreachable' | 'unexpected' | null
  lastSyncedAt: string | null
  workoutsAdded: number
}

export type DataKind =
  | 'workouts'
  | 'sleep'
  | 'restingHeartRate'
  | 'hrv'
  | 'respiratoryRate'
  | 'bloodOxygen'
  | 'wristTemperature'
  | 'steps'
  | 'activeEnergy'
  | 'restingEnergy'
  | 'weight'
  | 'bodyFat'
  | 'leanMass'
  | 'vo2Max'
  | 'nutrition'

/** `/api/me/data-coverage` (camelCase). Which days had data, per kind; a kind
 *  that never arrived is there with nulls. */
export interface DataCoverage {
  today: string
  windowDays: number
  kinds: { kind: DataKind; firstDay: string | null; lastDay: string | null; recentDays: number }[]
}

export interface ChangePasswordResponse {
  revokedTokens: number
}

/** POST /api/auth/tokens — the raw token is shown exactly once. */
export interface MintedToken {
  token: string
  tokenId: string
}

/** POST /api/auth/pairing — a code for the phone app, shown once as a QR code. */
export interface PairingCode {
  /** For asking what became of the code. */
  id: string
  code: string
  expiresAt: string
  /** Seconds the code is good for, counted from the server's answer. */
  expiresIn: number
}

/** GET /api/auth/pairing/{id} */
export interface PairingStatus {
  status: 'waiting' | 'connected' | 'expired'
  /** The name the phone gave for itself, once one has connected. */
  deviceName: string | null
  expiresAt: string
}

// ── invitations (camelCase) ──

/** A waiting invitation as the admin's list shows it: GET /api/admin/invites. */
export interface Invite {
  id: string
  /** Who it is for, in the words of the admin who made it. */
  displayName: string | null
  /** Username of the admin who made it. */
  createdBy: string
  createdAt: string
  expiresAt: string
}

/** POST /api/admin/invites — the code is shown exactly once, inside the link. */
export interface CreatedInvite extends Invite {
  code: string
}

/** POST /api/auth/invite/check — what the page behind the link is told before its form. */
export interface InviteCheck {
  displayName: string | null
  /** The admin it came from. */
  invitedBy: string
  expiresAt: string
}

// ── admin users (camelCase) ──

export interface AdminUserRow {
  id: string
  username: string
  displayName: string
  role: string
  isActive: boolean
  /** Can be looked at and not changed. Set through the API, not on this screen. */
  readOnly: boolean
  tokenCount: number
  lastSeenAt: string | null
  // Sync freshness (metadata only): when the last workout row arrived, and the
  // most recent day that has health metrics. Null for admins — they have no data.
  lastWorkoutSyncAt: string | null
  lastHealthDate: string | null
  /** How many workouts the account holds. Named before the account is deleted. */
  workoutCount: number
  // Which data categories this athlete shares with the coach (the MCP filters
  // its tool list against this). `dataConsentReportedAt` null = the app has
  // never reported, so the permissive default is in force — worth seeing,
  // since a failed push is otherwise silent.
  dataConsent: string[]
  dataConsentUpdatedAt: string | null
  dataConsentReportedAt: string | null
}

/** GET /api/admin/users/{id}/tokens — same shape as the self-service ApiTokenInfo. */
export type AdminTokenRow = ApiTokenInfo

export interface AuthEventRow {
  id: string
  event: string
  username: string | null
  actorUsername: string | null
  ip: string | null
  detail: Record<string, unknown> | null
  createdAt: string
}

export interface SystemStatus {
  appVersion: string
  backup: { file: string; sizeBytes: number; completedAt: string } | null
  backupCount: number
  dbSizeBytes: number
  migrationHead: string | null
  counts: Record<string, number>
}

export interface MapConfig {
  tileUrl: string
  attribution: string
  subdomains: string
}

export interface RuntimeConfig {
  map: MapConfig
  /** The coach endpoint's public address, when the server was told it; else the dashboard's own origin is used. */
  coachUrl: string | null
  /**
   * Where an assistant sends the athlete to sign in and approve it; null when
   * the coach is switched off. Usually the address the dashboard is open at.
   */
  coachSignInOrigin: string | null
}

// ── workouts (snake_case) ──

export interface WorkoutListItem {
  id: string
  activity_type: string
  start_date: string
  end_date: string
  duration: number | null
  total_distance: number | null
  total_energy_burned: number | null
  source: string | null
  plan_workout_id: string | null
  effort_score: number | null
  estimated_effort_score: number | null
  /** Heart rate as the workout ended and one and two minutes later, bpm. */
  end_heart_rate?: number | null
  heart_rate_after_1min?: number | null
  heart_rate_after_2min?: number | null
  /** The estimate Apple Health recorded for this workout, mL/kg/min. */
  vo2_max?: number | null
  /** The pair it was done in (GET /api/shoes). */
  shoe_id?: string | null
  /** Set when the run did not match the session it counts for. */
  plan_deviation?: PlanDeviation | null
  /** The coach's analysis of this workout was saved; its text is in the context. */
  has_analysis?: boolean
  created_at: string
  updated_at: string
}

/** What the coach concluded about one workout, written to the athlete.
 *  Plain text or light Markdown (lib/lightMarkdown.ts). `created_at` is when
 *  the first one was saved, `updated_at` when the text last changed. */
export interface WorkoutAnalysis {
  headline: string | null
  summary: string
  created_at: string
  updated_at: string
}

/** How a run differed from its planned session, as the phone worked it out,
 *  and what the athlete said about it. `planned` and `actual` are metres for
 *  the "distance" measure and seconds for "time". */
export interface PlanDeviation {
  kind: string // shorter | longer | different
  difference: string | null // for "different": structure | pace
  measure: string // distance | time
  planned: number
  actual: number
  estimated: boolean
  steps_planned: number | null
  steps_completed: number | null
  session_name: string | null
  reason: string | null // null until the athlete answers
  note: string | null
  detected_at: string
  answered_at: string | null
}

export interface WorkoutRead extends WorkoutListItem {
  data: Record<string, unknown>
}

/** What became of one workout in a file sent to POST /api/workouts/import. */
export interface ImportedWorkout {
  outcome: 'added' | 'already_there' | 'filled_in' | 'needs_activity'
  workout_id: string | null // null only for needs_activity
  activity_type: string | null
  start_date: string
  duration: number | null
  total_distance: number | null
}

/** GET /api/workouts/{id}/steps: a structured session's steps, planned
 *  against run. Unmatched, the steps are the watch's records alone and
 *  everything about the plan is null. Meters, seconds, seconds per km. */
export interface WorkoutSteps {
  workout_id: string
  matched: boolean
  reason: string | null
  session_id: string | null
  session_name: string | null
  steps: WorkoutStep[]
}

export interface WorkoutStep {
  role: string | null // warmup | work | recovery | cooldown
  block: number | null
  repeat: number | null
  repeats: number | null
  goal: { type: string; value: number | null } | null // distance | time | energy | open
  target: WorkoutStepTarget | null
  state: string | null // done | short | not_run
  activity_type: string | null
  started_at: string | null
  distance: number | null
  duration: number | null
  pace: number | null
  average_heart_rate: number | null
  in_target: boolean | null
  off_target: string | null // faster | slower | lower | higher
}

export interface WorkoutStepTarget {
  type: string // speed | heartRate | heartRateZone | cadence | power | powerZone
  min: number | null
  max: number | null
  zone: number | null
  pace_fast: number | null
  pace_slow: number | null
}

/** GET /api/workouts/{id}/context — server-held plan linkage for a workout.
 *  All three embeds nullable; entirely null for an unplanned run. Note the
 *  embedded feedback is snake_case, unlike the camelCase feedback resource. */
export interface WorkoutContext {
  workout_id: string
  plan_workout_id: string | null
  queue_item: WorkoutContextQueueItem | null
  plan: WorkoutContextPlan | null
  feedback: WorkoutContextFeedback | null
  plan_deviation?: PlanDeviation | null
  /** Null until the coach saves one; there for an unplanned run too. */
  analysis?: WorkoutAnalysis | null
}

export interface WorkoutContextQueueItem {
  id: string
  title: string
  description: string | null
  activity_type: string
  status: string // live status: pending | fetched | synced | completed | skipped
  scheduled_date: string | null
  plan_id: string | null
  workout_data: WorkoutComposition | null
  completed_at: string | null
}

export interface WorkoutContextPlan {
  id: string
  name: string
  activity_type: string
  status: string
  start_date: string
  end_date: string | null
}

export interface WorkoutContextFeedback {
  reason: string
  reason_note: string | null
  action: string // move | adjust | skip
  new_date: string | null
  scheduled_date: string
  dismissed: boolean
  created_at: string
}

export interface WorkoutSummaryRow {
  period: string
  activity_type: string | null
  count: number
  total_distance: number | null
  total_duration: number | null
  avg_distance: number | null
  avg_duration: number | null
  total_energy_burned: number | null
}

/** The run a best effort came from. `title` is the planned session it counts for, if any. */
export interface BestEffortWorkout {
  id: string
  start_date: string
  title: string | null
  total_distance: number | null
}

/** The fastest stretch of one distance among a set of runs. */
export interface BestEffort {
  time: number // seconds on the clock, pauses included
  pace: number // seconds per km
  start_distance: number // meters into the run
  started_at: string | null
  runs: number // how many runs of the set hold a stretch this long
  workout: BestEffortWorkout
}

export interface BestEffortDistance {
  distance: string // 1k | 5k | 10k | half_marathon | marathon
  distance_m: number
  all_time: BestEffort | null
  recent: BestEffort | null
  /** The recent best beat every effort from before the window. */
  new_best: boolean
  improved_by: number | null // seconds, when new_best
}

/** GET /api/workouts/best-efforts — snake_case, like the rest of the workouts family. */
export interface BestEfforts {
  activity_type: string
  window: { start_after: string; start_before: string | null }
  runs: number
  runs_with_splits: number
  recent_runs: number
  recent_runs_with_splits: number
  efforts: BestEffortDistance[]
}

// ── training load (GET /api/workouts/load; how it is worked out is in
//    backend/app/training_load.py) ──

/** `load` is effort (1–10) × minutes over the workouts that have an effort
 *  score; `minutes` and `workouts` count every workout, scored or not. */
export interface LoadTally {
  load: number
  minutes: number
  workouts: number
  unscored_workouts: number
  unscored_minutes: number
}

export interface ActivityLoad extends LoadTally {
  activity_type: string
}

export interface LoadTotals extends LoadTally {
  scored_workouts: number
  rated_workouts: number
  estimated_workouts: number
  by_activity: ActivityLoad[]
}

export interface DailyLoad {
  date: string
  load: number
  minutes: number
  workouts: number
  unscored_workouts: number
  /** null for an activity done that day without a score */
  load_by_activity: Record<string, number | null>
}

export interface WeeklyLoad extends LoadTally {
  week_start: string
  week_end: string
  days: number
  /** false for the week today falls in */
  complete: boolean
  days_without_workout: number
  by_activity: ActivityLoad[]
}

export interface LoadWindow extends LoadTally {
  start_date: string
  end_date: string
  days: number
  days_without_workout: number
}

export interface LoadBaseline extends LoadWindow {
  load_per_week: number
  minutes_per_week: number
}

export interface ActivityComparison {
  activity_type: string
  recent_load: number
  baseline_load_per_week: number
  ratio: number | null
  recent_minutes: number
  baseline_minutes_per_week: number
}

export interface LoadComparison {
  status: 'ok' | 'not_enough_history' | 'no_baseline'
  history_days: number
  /** the last seven complete days */
  recent: LoadWindow
  /** the 28 days before those, which `recent` is not part of */
  baseline: LoadBaseline | null
  ratio: number | null
  change_percent: number | null
  by_activity: ActivityComparison[]
}

export interface TrainingLoad {
  start_date: string
  end_date: string
  timezone: string
  totals: LoadTotals
  comparison: LoadComparison
  /** newest first */
  weekly: WeeklyLoad[]
  daily: DailyLoad[] | null
}

/** Element of data.splits (HealthKit composition; fields may be absent). */
export interface WorkoutSplit {
  index?: number
  pace?: number // seconds per km
  distance?: number // meters
  duration?: number // seconds
  startDate?: string
  endDate?: string
  averageHeartRate?: number
  averageCadence?: number
  elevationGain?: number
  elevationLoss?: number
}

export interface TimedSample {
  value: number
  timestamp: string
}

export interface RoutePoint {
  latitude: number
  longitude: number
  altitude?: number
  speed?: number
  timestamp?: string
}

// ── queue (snake_case) ──

export interface QueueItem {
  id: string
  activity_type: string
  title: string
  description: string | null
  workout_data: WorkoutComposition | null
  plan_id: string | null
  status: string // pending | fetched | synced | completed
  scheduled_date: string | null
  created_at: string
  fetched_at: string | null
  completed_at: string | null
}

export interface CompositionGoal {
  type?: string // time | distance | open
  unit?: string
  value?: number
}

export interface CompositionStep {
  goal?: CompositionGoal
  purpose?: string // warmup | work | rest | cooldown
}

export interface WorkoutComposition {
  displayName?: string
  activityType?: string
  scheduledDate?: string
  location?: string
  warmup?: CompositionStep
  cooldown?: CompositionStep
  blocks?: { steps?: CompositionStep[]; iterations?: number }[]
  [key: string]: unknown
}

// ── shoes and fuelling (camelCase, meters, ml, g, mg) ──

export interface Shoe {
  id: string
  name: string
  distance: number // everything run in the pair so far
  retiredAt: string | null
}

export interface FuelEntry {
  id: string
  name: string
  kind: string // drink | gel | other
  volumeMl: number | null
  carbsG: number | null
  caffeineMg: number | null
  atDistance: number | null
}

/** GET /api/workouts/{id}/fuel: what was taken. The plan is there too. */
export interface WorkoutFuel {
  entries: FuelEntry[]
  summary: { volumeMl: number; carbsG: number; caffeineMg: number }
}

// ── feedback (camelCase) ──

export interface FeedbackItem {
  id: string
  workoutId: string
  workoutName: string
  scheduledDate: string
  detectedAt: string
  acknowledgedAt: string | null
  reason: string // busy | tired | weather | soreness | motivation | other
  reasonNote: string | null
  action: string // move | adjust | skip
  newDate: string | null
  dismissed: boolean
}

// ── health metrics (snake_case) ──

export interface SleepStages {
  awake?: number
  rem?: number
  core?: number
  deep?: number
  /** Asleep, with no stage recorded. Part of sleep_duration. */
  unspecified?: number
}

export interface HealthMetricsDay {
  date: string
  sleep_duration: number | null // seconds
  sleep_stages: SleepStages | null // seconds per stage
  resting_heart_rate: number | null
  hrv_sdnn: number | null
  weight: number | null
  vo2_max: number | null
  steps: number | null
  /** Movement + exercise. Already includes workout burn — never add a workout's
   *  own energy on top, that double-counts the session. */
  active_energy_burned: number | null
  /** Resting burn. Null on days synced by an app build that predates it. */
  basal_energy_burned: number | null
  body_fat_percentage: number | null
  lean_body_mass: number | null
  respiratory_rate: number | null
  spo2: number | null
  wrist_temperature?: number | null
  created_at: string
  updated_at: string
}

/** One day's main sleep, from GET /api/health/sleep/nights. The two moments
 *  carry the offset of the answer's own zone, which is the one to show them in. */
export interface SleepNight {
  date: string
  fell_asleep: string
  woke_up: string
  /** Where it was slept, or the answer's `timezone` when not known. */
  time_zone: string
  asleep_seconds: number
  awake_seconds: number
  unrecorded_seconds: number
  awakenings: number
  other_sleep_seconds: number
  /** False for a night still going on or under three hours: not in `typical`. */
  counted: boolean
}

export interface SleepNights {
  timezone: string
  timezone_is_athletes: boolean
  start_date: string
  end_date: string
  typical: {
    status: 'ok' | 'not_enough_nights'
    nights: number
    min_nights: number
    /** Clock times, "23:12". */
    fell_asleep: string | null
    fell_asleep_spread_minutes: number | null
    woke_up: string | null
    woke_up_spread_minutes: number | null
  }
  /** Newest first. */
  nights: SleepNight[]
}

/** GET /api/health/metrics/usual: the last 7 complete days of a metric next to
 *  the 28 before them. Null where too few days have a reading. */
export interface MetricUsual {
  unit: string
  status: 'ok' | 'not_enough_readings'
  recent: { mean: number | null; readings: number }
  usual: {
    median: number | null
    spread: number | null
    low: number | null
    high: number | null
    readings: number
  }
  difference: number | null
}

export interface UsualWindow {
  start_date: string
  end_date: string
  days: number
  min_readings: number
}

export interface MetricsUsual {
  timezone: string
  recent: UsualWindow
  usual: UsualWindow
  /** Keyed by the metric's name in `HealthMetricsDay`. */
  metrics: Partial<Record<string, MetricUsual>>
}

// ── nutrition (snake_case, like health metrics) ──

export interface NutritionDay {
  date: string
  energy_kcal: number | null
  carbs_g: number | null
  protein_g: number | null
  fat_g: number | null
  saturated_fat_g: number | null
  fiber_g: number | null
  sugar_g: number | null
  sodium_mg: number | null
  potassium_mg: number | null
  cholesterol_mg: number | null
  water_ml: number | null
  caffeine_mg: number | null
  micros: Record<string, number> | null
  entry_count: number | null
  sources: string[] | null
  /** Day was still in progress when synced — totals are incomplete. */
  partial: boolean
  created_at: string
  updated_at: string
}

export interface NutritionPeriod {
  period_start: string
  period_end: string
  days_logged: number
  days_partial: number
  days_in_period: number
  /** Per-logged-day averages, keyed by the same names as NutritionDay. */
  nutrition: Record<string, number | null>
  protein_g_per_kg: number | null
  body: {
    weigh_ins: number
    weight_avg: number | null
    weight_start: number | null
    weight_end: number | null
    /** Least-squares fit across the readings' span, NOT last minus first. */
    weight_change: number | null
    /** Residual scatter around that fit — a change of the same order is noise. */
    weight_sd: number | null
  }
  training: {
    workouts: number
    distance_km: number | null
    duration_min: number | null
    /** Workout burn only. A subset of expenditure.active_kcal_avg, not an addend. */
    energy_kcal: number | null
  }
  /** Energy out. Each average carries its own day count because the three cover
   *  different day sets — a balance needs a day with both a complete intake and
   *  a complete TDEE, so it is routinely the smallest of them. */
  expenditure: {
    days_with_energy: number
    active_kcal_avg: number | null
    basal_kcal_avg: number | null
    days_with_tdee: number
    tdee_kcal_avg: number | null
    days_with_balance: number
    balance_kcal_avg: number | null
  }
}

export interface NutritionSummary {
  period: string
  start_date: string
  end_date: string
  periods: NutritionPeriod[]
}

// ── plans (snake_case; metadata JSONB is LLM-authored) ──

export interface PlanPhase {
  name?: string
  /** The plan's week numbers; read them with lib/planWeeks.ts. */
  weeks?: string | number | number[]
  focus?: string
  [key: string]: unknown
}

/**
 * Goals are usually objects like {type: "weekly_volume", target: 20, unit:
 * "km", by_week: 4} or {type, detail|description}, but the schema is
 * LLM-authored and open — render via PlanDetail's formatter, never String().
 */
export type PlanGoal = string | Record<string, unknown>

export interface PlanMetadata {
  goals?: PlanGoal[]
  // LLM-authored: historically an array of goal-like entries; the playbook now
  // also teaches a dict form ({max_weekly_km: 30, ...}) that the validator reads.
  guardrails?: PlanGoal[] | Record<string, unknown>
  phases?: PlanPhase[]
  athlete_context?: string
  background?: string
  schedule?: PlanSchedule
  [key: string]: unknown
}

/** Queue-derived run counts; a schedule-only strength plan is all zeros. */
export interface PlanProgress {
  runs_total: number
  runs_completed: number
  runs_skipped: number
  runs_remaining: number
}

export interface Plan {
  id: string
  name: string
  activity_type: string
  status: string // active | completed | archived | ... (free string)
  start_date: string
  end_date: string | null
  description: string | null
  metadata: PlanMetadata
  created_at: string
  updated_at: string
  progress: PlanProgress | null
  /** Active plan that looks done — offer the celebrate-and-complete flow. */
  finishable: boolean
  /** The races the plan names, soonest first, past ones too (since 0.1.51). */
  races?: PlanRace[]
}

/** A race a plan names, read by the server from wherever the coach wrote it. */
export interface PlanRace {
  name: string | null
  /** yyyy-MM-dd, a day, not a moment. */
  date: string
  /** "A": the race the plan builds to; "B": one on the way. */
  priority: 'A' | 'B'
}

/** How a plan went (GET /api/plans/{id}/summary). Meters and seconds. */
export interface PlanSummary {
  plan_id: string
  /** The days counted: a plan stopped early ends here before its own end date. */
  start_date: string
  end_date: string
  days: number
  in_progress: boolean
  sessions: PlanProgress
  totals: {
    workouts: number
    distance: number
    duration: number
    planned_workouts: number
    extra_workouts: number
  }
  weeks: PlanSummaryWeek[]
  weekly_distance: PlanChange | null
  longest_run: PlanChange | null
  vo2_max: { first: PlanReading; last: PlanReading; highest: PlanReading; readings: number } | null
  resting_heart_rate: { first: { value: number; days: number }; last: { value: number; days: number } } | null
  setbacks: PlanSetback[]
  goals: PlanSummaryGoal[]
  completion: { completed_on: string | null; rating: number | null; feedback: string | null } | null
  review: PlanReview | null
}

export interface PlanSummaryWeek {
  /** Week 1 is the seven days that begin on the start date. */
  week: number
  start_date: string
  end_date: string
  /** False for a last week cut short. */
  complete: boolean
  workouts: number
  distance: number
  duration: number
  longest_distance: number | null
}

/** The first week with a workout, the best week and the last full one. */
export interface PlanChange {
  first: { week: number; value: number }
  best: { week: number; value: number }
  last: { week: number; value: number }
}

export interface PlanReading {
  date: string
  value: number
}

export interface PlanSetback {
  kind: string // illness | injury
  start_date: string
  end_date: string | null
  body_part: string | null
}

export type GoalOutcome = 'met' | 'partly' | 'missed'

export interface PlanSummaryGoal {
  /** The goal's place in metadata.goals, from 1. */
  position: number
  type: string
  target: number | string | null
  unit: string | null
  description: string | null
  /** `actual` is the plan's best. `week` is the week the target was first
   *  reached, which need not be the week of the best; the best week when it
   *  never was. */
  measured: { actual: number; met: boolean; week: number } | null
  /** The coach's verdict, from the review. */
  outcome: { outcome: GoalOutcome; note: string | null } | null
}

/** The coach's look back on a plan: light Markdown, like a workout's analysis. */
export interface PlanReview {
  headline: string | null
  summary: string
  created_at: string
  updated_at: string
}

export interface PlanCompleteResponse {
  plan: Plan
  /** Another already-active same-activity plan; null → nudge "ask your coach". */
  next_plan: Plan | null
}

// plan schedule (camelCase)
export interface PlanScheduleDay {
  title: string
  routineId?: string | null
}

/** One session on its own date, outside the weekly pattern. */
export interface PlanScheduleSession {
  date: string
  title: string
  routineId?: string | null
}

export interface PlanSchedule {
  /** Always present; for a schedule of dated sessions only, the first one's date. */
  startDate: string
  weeks: number
  /** Empty when the plan has no weekly pattern. */
  days: Partial<Record<'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun', PlanScheduleDay>>
  sessions?: PlanScheduleSession[]
  /** Dates on which the weekly pattern's occurrence is left out. */
  skipDates?: string[]
  time?: string | null
  timezone?: string | null
}

export interface ScheduledSession {
  date: string
  weekday: string
  title: string
  routineId: string | null
  /** False for a session on its own date, true for a weekly occurrence. */
  recurring: boolean
  conflict: boolean
  conflictsWith: string[]
}

export interface PlanScheduleResponse {
  planId: string
  schedule: PlanSchedule | null
  sessions: ScheduledSession[]
  warnings: string[]
}

// ── plan validation (snake_case — unlike the schedule endpoint above) ──

export interface ValidationWarning {
  code: string
  severity: 'critical' | 'warn' | 'info'
  message: string
  week: string | null // ISO date of the week's Monday
  data: Record<string, unknown>
  estimated: boolean
}

export interface WeekSummary {
  week_start: string
  planned_km: number
  actual_km: number
  total_km: number
  run_days: number
  hard_days: number
  longest_km: number
  baseline_km: number | null
  ratio: number | null
  estimated: boolean
}

export interface PlanValidateResponse {
  plan_id: string
  warnings: ValidationWarning[]
  weeks: WeekSummary[]
}

// ── plan notes (mixed casing — matches wire exactly) ──

export type NoteKind =
  | 'decision'
  | 'preference'
  | 'constraint'
  | 'life_context'
  | 'observation'
  | 'blocker'
  | 'feedback'

export interface PlanNote {
  id: string
  planId: string | null
  kind: NoteKind
  summary: string
  body: string | null
  importance: number // 1-3
  conversationId: string | null
  expiresAt: string | null
  created_at: string
  updated_at: string
}

export interface PlanNoteContext {
  plan: Plan | null
  notes: PlanNote[]
  last_note_age_days: number | null
  continuity_hint: string
}

// ── calendar (camelCase, hand-built server side) ──

export interface CalendarEntry {
  date: string
  kind: 'run' | 'strength'
  title: string
  activityType: string
  status: string | null
  planId: string | null
  planName: string | null
  routineId: string | null
  /** The watch-queue item behind a run; null for strength sessions. */
  queueId: string | null
  /** The recorded workout, once there is one. */
  workoutId: string | null
  completed: boolean
  conflict: boolean
}

export interface CalendarResponse {
  from: string
  to: string
  entries: CalendarEntry[]
}

// ── OAuth approval page (camelCase, like auth) ──

/** A connection an assistant is waiting for the athlete to approve. */
export interface OAuthConsentRequest {
  id: string
  /** What the app calls itself. Shown only when `recognised`. */
  clientName: string | null
  /** The host that publishes the app's identity, which it cannot make up. */
  clientHost: string
  recognised: boolean
  /** Where the browser goes with the answer. */
  redirectHost: string
  /** The answer goes to a program on this computer, not to a website. */
  loopback: boolean
  expiresAt: string
}

export interface OAuthRedirect {
  redirectTo: string
}
