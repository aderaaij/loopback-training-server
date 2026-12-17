// What goes into the QR code that connects the phone app, and the check on
// the address it carries. Pure string work, like coachSetup.ts. The app's half
// is PairingLink.swift in loopback-training-app: the two have to agree on the
// link's shape.

import { t } from './language'

// Where the link lives: a page of the app's own site. It is not a link on the
// app's URL scheme, because it carries a live code and iOS hands a scheme to
// any app that claims it. A link on a domain goes only to the app that domain
// vouches for, and on a phone without the app it opens a page that says how
// to get it. This server never talks to that site, and neither does the app:
// the phone's own system decides where the link goes.
export const APP_SITE = 'https://loopback.ardenlab.dev/'
const APP_LINK = `${APP_SITE}connect/`

/**
 * The link the app reads from the QR code, or is opened with on the phone
 * itself. It names the account as well as the server, because the app asks
 * "connect as … to …?" before it does anything, and on a server with several
 * athletes the address alone does not say whose code this is. The app then
 * holds the server to it: a code that turns out to belong to someone else is
 * dropped.
 *
 * Everything sits after the `#`. A browser does not send that part, so when
 * the link does open the site's page, the site learns neither this server's
 * address nor the code.
 */
export function pairingLink(serverUrl: string, code: string, username: string): string {
  const part = encodeURIComponent
  return `${APP_LINK}#server=${part(serverUrl)}&user=${part(username)}&code=${part(code)}`
}

export interface PhoneAddress {
  /** The address as it goes into the QR code, or null when it cannot be used. */
  url: string | null
  /** Why it cannot be used, in words for the person typing it. */
  problem: string | null
}

// Names and addresses that mean "this computer" to whoever uses them.
const OWN_MACHINE = /^(localhost|0\.0\.0\.0|127(\.\d{1,3}){3}|\[::1?\])$/i

/**
 * The dashboard fills in the address it is open at, which is right whenever
 * the phone can open the dashboard at that address too. It is wrong when the
 * dashboard is open on the server itself, at localhost: the phone would look
 * for the server on the phone.
 *
 * The same holds for the link that invites someone (lib/invite.ts), which is
 * opened on a device of theirs: `who` says which of the two the messages name.
 */
export function checkPhoneAddress(input: string, who: 'phone' | 'device' = 'phone'): PhoneAddress {
  const text = input.trim()
  if (!text) {
    return {
      url: null,
      problem:
        who === 'phone'
          ? t('Enter the address the phone should connect to.')
          : t('Enter the address their device should connect to.'),
    }
  }
  const notAnAddress = t('Enter the full address, starting with http:// or https://.')
  let parsed: URL
  try {
    parsed = new URL(text)
  } catch {
    return { url: null, problem: notAnAddress }
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return { url: null, problem: notAnAddress }
  }
  if (OWN_MACHINE.test(parsed.hostname)) {
    return {
      url: null,
      problem:
        who === 'phone'
          ? t(
              'This address only works on this computer. Enter the one the phone can reach: the server’s name or IP address on your network, with the same port.',
            )
          : t(
              'This address only works on this computer. Enter the one their device can reach: the server’s name or IP address on your network, with the same port.',
            ),
    }
  }
  return { url: parsed.origin + parsed.pathname.replace(/\/+$/, ''), problem: null }
}

/** Whether this page is open on an iPhone or iPad, where the app can be opened by a link. */
export function onApplePhone(): boolean {
  const ua = navigator.userAgent
  // An iPad asks for desktop sites as a Mac, and is told apart by its touch screen.
  return /iPhone|iPad|iPod/.test(ua) || (ua.includes('Macintosh') && navigator.maxTouchPoints > 1)
}
