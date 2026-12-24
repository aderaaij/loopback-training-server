// The address the app on a Garmin watch is given, checked before the athlete
// copies it over. The watch app asks for its sessions through Garmin Connect
// on the phone, which only opens https addresses, so this is stricter than
// the check for the phone app (lib/phonePairing.ts). The server's half is
// backend/app/routes/watch.py.

import { t } from './language'
import { checkPhoneAddress } from './phonePairing'
import type { PhoneAddress } from './phonePairing'
import { reachOf } from './reach'

export function checkWatchAddress(input: string): PhoneAddress {
  const checked = checkPhoneAddress(input)
  if (checked.url && !checked.url.startsWith('https://')) {
    return {
      url: null,
      problem: t('A Garmin watch only connects to an address that starts with https://. Enter one, or set up HTTPS for this server first.'),
    }
  }
  return checked
}

/** The line under the address. It says what is known, and what was never tried. */
export function watchHint(url: string | null): string {
  const kind = reachOf(url)?.kind
  if (kind === 'tailnet' || kind === 'private') {
    return t(
      'This address only works on your own network or VPN, so the phone has to be on it. Whether Garmin Connect then reaches the server has not been tested; a public address is the safer choice.',
    )
  }
  return t(
    'The watch reaches the server through Garmin Connect on your phone, so the phone has to be able to open this address.',
  )
}
