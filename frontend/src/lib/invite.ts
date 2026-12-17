// The link an admin hands out to invite someone, and what the page behind it
// takes from it. Pure string work, like phonePairing.ts. The server's half is
// backend/app/invites.py.

/**
 * The link opens this dashboard's own /join page. The code sits after the
 * `#`: a browser does not send that part, so the code is in no server log and
 * no referrer, and the page hands it over in the body of a request.
 */
export function inviteLink(serverUrl: string, code: string): string {
  return `${serverUrl}/join#code=${encodeURIComponent(code)}`
}

/** The code in the address the join page was opened at, or null when there is none. */
export function inviteCodeFrom(hash: string): string | null {
  return new URLSearchParams(hash.replace(/^#/, '')).get('code') || null
}

import { t } from './language'

// The server's rule (backend/app/invites.py), so the form can say what is
// wrong before it asks. The server decides; this only saves a round trip.
const USERNAME = /^[a-z0-9._-]{1,32}$/

export const MIN_PASSWORD = 8

/** The username as the server will store it. */
export function normalizeUsername(input: string): string {
  return input.trim().toLowerCase()
}

/** Why a username cannot be used, in words for the person typing it, or null. */
export function usernameProblem(input: string): string | null {
  const name = normalizeUsername(input)
  if (!name) return t('Pick a username.')
  if (name.length > 32) return t('A username is at most 32 characters.')
  if (!USERNAME.test(name)) return t('Use letters, digits, dots, hyphens or underscores, without spaces.')
  return null
}

/**
 * A username to start from, out of the name the admin gave: "Zoë Rivera"
 * becomes "zoe". Only a suggestion, the person can type over it.
 */
export function suggestUsername(displayName: string | null | undefined): string {
  const first = (displayName ?? '').trim().split(/\s+/)[0] ?? ''
  return first
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '') // accents, split off by the line above
    .toLowerCase()
    .replace(/[^a-z0-9._-]/g, '')
    .slice(0, 32)
}
