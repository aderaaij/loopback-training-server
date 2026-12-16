// What another device needs before it can open an address of this server, in
// words for whoever is about to hand that address out. Pure string work, like
// phonePairing.ts: the dashboard cannot test a network it is not on, but the
// address itself often says which kind of network it is, and each kind fails
// in its own silent way. A link to a server the device cannot reach opens
// nothing at all, so none of this can be said on the page behind the link: it
// has to be said here, before the link is sent.
//
// A server is put within reach in many ways (a domain with HTTPS, a tunnel, a
// tailnet, another VPN, the home network and nothing else), and an address
// does not name the way. So this only says what an address proves: a
// Tailscale address is one, a private address is on a network a device has
// to be on, and a name is left alone, since a public one asks nothing of
// anybody and that is the common case.

import { t } from './language'

export type ReachKind =
  /** A Tailscale name or address: the device has to be on the tailnet, and let through by its rules. */
  | 'tailnet'
  /**
   * An address that only exists on a private network: the one the server is
   * on, or a VPN that leads to it (WireGuard, ZeroTier and the like hand out
   * addresses from the same ranges, so the two cannot be told apart).
   */
  | 'private'
  /** Anything else: a public name, or one this file cannot tell apart from one. */
  | 'other'

export interface Reach {
  kind: ReachKind
  host: string
  /** Always given, also when the address leaves it out: access rules are written per port. */
  port: string
}

// Tailscale hands out 100.64.0.0/10, and names under ts.net.
function isTailnetHost(host: string): boolean {
  if (/\.ts\.net$/i.test(host)) return true
  const v4 = /^100\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/.exec(host)
  if (v4) return Number(v4[1]) >= 64 && Number(v4[1]) <= 127
  return /^\[fd7a:115c:a1e0:/i.test(host)
}

// A name without a dot is left out on purpose: it is a machine on the home
// network as often as it is a machine on a tailnet.
function isPrivateHost(host: string): boolean {
  if (/\.(local|lan|home|internal|home\.arpa)$/i.test(host)) return true
  const v4 = /^(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/.exec(host)
  if (!v4) return false
  const [a, b] = [Number(v4[1]), Number(v4[2])]
  return a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 169 && b === 254)
}

/** How a device gets to `url`, or null when it is not an address. */
export function reachOf(url: string | null | undefined): Reach | null {
  if (!url) return null
  let parsed: URL
  try {
    parsed = new URL(url)
  } catch {
    return null
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null
  const host = parsed.hostname
  const port = parsed.port || (parsed.protocol === 'https:' ? '443' : '80')
  return { kind: isTailnetHost(host) ? 'tailnet' : isPrivateHost(host) ? 'private' : 'other', host, port }
}

function sameAddress(a: Reach, b: Reach): boolean {
  return a.host.toLowerCase() === b.host.toLowerCase() && a.port === b.port
}

/**
 * The address an assistant sends the athlete to, to sign in and approve it,
 * when that is an address of its own: one the server was told about, and
 * neither the one this dashboard is open at nor the one being handed out.
 * Null otherwise, which is the usual case.
 */
export function separateSignIn(signInOrigin: string | null | undefined, ...known: (string | null)[]): Reach | null {
  const signIn = reachOf(signInOrigin)
  if (!signIn) return null
  for (const address of known) {
    const reach = reachOf(address)
    if (reach && sameAddress(reach, signIn)) return null
  }
  return signIn
}

export interface Need {
  /** The thing itself, in a few words. */
  lead: string
  /** What it takes, or why. */
  body: string
}

/**
 * What the admin has to see to before an invitation link opens for someone,
 * as a short list. Empty when the address says nothing in particular.
 */
export function inviteNeeds(reach: Reach | null, signIn: Reach | null): Need[] {
  if (reach?.kind === 'private') {
    return [
      {
        lead: t('Their device on the server’s network, or on a VPN that leads to it.'),
        body: t(
          'At home that is your own network. Over a VPN (WireGuard, ZeroTier and the like) it is that VPN set up on each of their devices and switched on, and let through to {host} on port {port}. Anywhere else the link does not open, and their phone cannot reach the server.',
          { host: reach.host, port: reach.port },
        ),
      },
    ]
  }
  if (reach?.kind !== 'tailnet') return []
  const needs: Need[] = [
    {
      lead: t('Tailscale on every device they will use.'),
      body: t('The phone the app runs on, and whatever opens this link: installed, signed in and switched on.'),
    },
    {
      lead: t('A place on your tailnet.'),
      body: t(
        'Invite them on the Users page of the Tailscale admin console, or share the server’s device with them on the Machines page.',
      ),
    },
    {
      lead: t('Access to {host} on port {port}.', { host: reach.host, port: reach.port }),
      body: t(
        'A tailnet starts out letting every device reach every other. If yours has rules of its own (Access controls in the admin console), add one for them: being on the tailnet is then not enough.',
      ),
    },
  ]
  if (signIn) {
    needs.push({
      lead: t('The same access to {host} on port {port}.', { host: signIn.host, port: signIn.port }),
      body: t('An AI coach sends them to that address to sign in and approve it.'),
    })
  }
  return needs
}

/**
 * The line under the address in the phone's QR dialog. Its reader is the
 * athlete, who may not be the one running the server or its network.
 */
export function phoneHint(reach: Reach | null): string {
  if (reach?.kind === 'tailnet') {
    return t(
      'This is a Tailscale address, so the phone needs Tailscale installed, signed in and switched on. If the app still cannot connect, whoever runs the tailnet has to allow the phone to reach {host} on port {port}.',
      { host: reach.host, port: reach.port },
    )
  }
  if (reach?.kind === 'private') {
    return t(
      'This is a private address, so the phone connects only while it is on the server’s network, or on a VPN that leads to it.',
    )
  }
  return t(
    'The phone connects to this address, so it has to be able to reach it. A public address works from anywhere. One that only works on your network or VPN needs the phone on it.',
  )
}

/**
 * What to send along with an invitation link, written to the person invited:
 * the one text that reaches them before a link that may not open. Ends where
 * the link goes.
 */
export function inviteNote(reach: Reach | null, goodUntil: string): string {
  const lines = [t('You are invited to Loopback, a training log on a private server.'), '']
  if (reach?.kind === 'tailnet') {
    lines.push(
      t('The server is on a Tailscale network, so the link only opens once you are on it:'),
      t('1. Install Tailscale on your phone, and on your computer if you will use that too.'),
      t('2. Sign in to Tailscale with the account that was invited to the network.'),
      t('3. Switch Tailscale on.'),
      '',
    )
  } else if (reach?.kind === 'private') {
    lines.push(
      t(
        'The server is on a private network, so the link only opens while your device is on it: the same Wi-Fi as the server, or the VPN you were set up with, switched on.',
      ),
      '',
    )
  }
  lines.push(t('The link works once, until {date}. Open it and pick a username and a password:', { date: goodUntil }))
  return lines.join('\n')
}

/**
 * Whether this browser gets an answer from another address of the server.
 * Asked without reading the answer (no-cors), since the other address is
 * another origin: an answer of any kind means the address is reachable, and
 * a device kept out by a network's rules gets none before the time is up.
 */
export async function canReach(origin: string): Promise<boolean> {
  try {
    await fetch(`${origin}/api/health`, { mode: 'no-cors', cache: 'no-store', signal: AbortSignal.timeout(6000) })
    return true
  } catch {
    return false
  }
}

/** False for a check this page is not allowed to make: plain http, asked from a page on https. */
export function canAsk(origin: string): boolean {
  return !(window.location.protocol === 'https:' && origin.startsWith('http:'))
}
