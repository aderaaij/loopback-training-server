import {
  Barbell,
  Bicycle,
  Boat,
  Infinity as InfinityIcon,
  PersonSimpleRun,
  PersonSimpleSki,
  PersonSimpleTaiChi,
  PersonSimpleWalk,
  Pulse,
} from '@phosphor-icons/react'
import type { Icon } from '@phosphor-icons/react'
import { t } from './language'

export interface ActivityMeta {
  icon: Icon
  color: string
  label: string
}

/** Real activity_type values in the DB, mapped to the design's iconography. */
const ACTIVITIES: Record<string, Omit<ActivityMeta, 'label'>> = {
  running: { icon: PersonSimpleRun, color: 'var(--accent)' },
  traditionalStrength: { icon: Barbell, color: 'var(--purple)' },
  flexibility: { icon: PersonSimpleTaiChi, color: 'var(--teal)' },
  walking: { icon: PersonSimpleWalk, color: 'var(--green)' },
  cycling: { icon: Bicycle, color: 'var(--blue)' },
  snowboarding: { icon: PersonSimpleSki, color: 'var(--teal)' },
  elliptical: { icon: InfinityIcon, color: 'var(--steel)' },
  rowing: { icon: Boat, color: 'var(--steel)' },
  mixedCardio: { icon: Pulse, color: 'var(--orange)' },
  other: { icon: Pulse, color: 'var(--text-3)' },
}

/** An activity type's name. Spelled out so each one is a text `t()` can find. */
export function activityLabel(type: string): string {
  switch (type) {
    case 'running':
      return t('Running')
    case 'walking':
      return t('Walking')
    case 'cycling':
      return t('Cycling')
    case 'traditionalStrength':
      return t('Strength')
    case 'flexibility':
      return t('Flexibility')
    case 'mixedCardio':
      return t('Mixed cardio')
    case 'rowing':
      return t('Rowing')
    case 'elliptical':
      return t('Elliptical')
    case 'snowboarding':
      return t('Snowboarding')
    case 'other':
      return t('Other')
    default:
      return type
  }
}

export function activityMeta(type: string | null | undefined): ActivityMeta {
  // strength sessions on the calendar arrive as kind:"strength"
  const known = type === 'strength' ? 'traditionalStrength' : type
  if (known && ACTIVITIES[known]) return { ...ACTIVITIES[known], label: activityLabel(known) }
  return { icon: Pulse, color: 'var(--text-3)', label: type || t('Workout') }
}

export const ACTIVITY_FILTERS = Object.keys(ACTIVITIES)

/** Source bundle-id → display name + badge color (real prefixes from the DB). */
const SOURCES: [prefix: string, name: string, color: string][] = [
  ['com.apple.health', 'Apple Health', '#E8E2D6'],
  ['com.strava', 'Strava', '#FC5200'],
  ['com.hevyapp', 'Hevy', '#6E91FF'],
  ['com.garmin', 'Garmin', '#48C7C7'],
  ['com.bowery-digital.bend', 'Bend', '#7C5CFF'],
]

export function sourceMeta(source: string | null | undefined): { name: string; color: string } {
  if (!source) return { name: t('Unknown'), color: 'var(--text-3)' }
  const lower = source.toLowerCase()
  for (const [prefix, name, color] of SOURCES) {
    if (lower.startsWith(prefix.toLowerCase())) return { name, color }
  }
  const tail = source.split('.').filter(Boolean).pop() ?? source
  return { name: tail, color: 'var(--text-3)' }
}

/** Effort 1-10 → color ramp from the design. */
export function effortColor(effort: number | null | undefined): string {
  if (effort == null) return 'var(--faint)'
  if (effort >= 8) return 'var(--red)'
  if (effort >= 6) return 'var(--amber)'
  if (effort >= 4) return 'var(--green)'
  return 'var(--blue)'
}

/** Status chip colors (queue lifecycle + calendar). */
export function statusChip(status: string | null | undefined): { color: string; bg: string } {
  const k = (status ?? '').toLowerCase()
  if (k === 'done' || k === 'completed') return { color: '#5FB98A', bg: 'rgba(95,185,138,0.14)' }
  if (k === 'synced' || k === 'fetched') return { color: '#6E91FF', bg: 'rgba(110,145,255,0.14)' }
  if (k === 'missed') return { color: '#DC4A3B', bg: 'rgba(220,74,59,0.14)' }
  if (k === 'warn') return { color: '#E8A33D', bg: 'rgba(232,163,61,0.14)' }
  return { color: '#9A9286', bg: 'rgba(245,235,220,0.07)' }
}

/**
 * A queue, calendar or plan status in words. Spelled out so each one is a
 * text `t()` can find; a status the server adds later shows as it was sent.
 */
export function statusLabel(status: string): string {
  switch (status) {
    case 'pending':
      return t('pending')
    case 'fetched':
      return t('fetched')
    case 'synced':
      return t('synced')
    case 'completed':
      return t('completed')
    case 'skipped':
      return t('skipped')
    case 'missed':
      return t('missed')
    case 'planned':
      return t('planned')
    case 'active':
      return t('active')
    case 'archived':
      return t('archived')
    case 'upcoming':
      return t('upcoming')
    case 'abandoned':
      return t('abandoned')
    default:
      return status
  }
}

/** Why a session was missed, in words. Spelled out so each one is a text `t()` can find. */
export function missedReasonLabel(reason: string): string {
  switch (reason) {
    case 'busy':
      return t('Too busy')
    case 'tired':
      return t('Tired')
    case 'weather':
      return t('Weather')
    case 'soreness':
      return t('Soreness')
    case 'sick':
      return t('Sick')
    case 'injured':
      return t('Injured')
    case 'motivation':
      return t('Motivation')
    case 'other':
      return t('Other', undefined, 'reason')
    default:
      return reason
  }
}

export const NOTE_KINDS: Record<string, { color: string }> = {
  decision: { color: '#6E91FF' },
  preference: { color: '#9C86FF' },
  constraint: { color: '#E8A33D' },
  life_context: { color: '#48C7C7' },
  observation: { color: '#5FB98A' },
  blocker: { color: '#DC4A3B' },
  feedback: { color: '#D9A93E' },
}

/** A note's kind in the dashboard's language; one the dashboard does not know shows as it was sent. */
export function noteKindLabel(kind: string): string {
  switch (kind) {
    case 'decision':
      return t('Decision')
    case 'preference':
      return t('Preference')
    case 'constraint':
      return t('Constraint')
    case 'life_context':
      return t('Context')
    case 'observation':
      return t('Observation')
    case 'blocker':
      return t('Blocker')
    case 'feedback':
      return t('Feedback')
    default:
      return kind
  }
}

/** The same for a filter over several notes of that kind. */
export function noteKindPlural(kind: string): string {
  switch (kind) {
    case 'decision':
      return t('Decisions')
    case 'preference':
      return t('Preferences')
    case 'constraint':
      return t('Constraints')
    case 'life_context':
      return t('Contexts')
    case 'observation':
      return t('Observations')
    case 'blocker':
      return t('Blockers')
    case 'feedback':
      return t('Feedbacks')
    default:
      return kind
  }
}
