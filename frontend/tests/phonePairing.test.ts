/*
 * The link in the QR code that connects the phone app, and the check on the
 * address it carries (lib/phonePairing.ts). The app reads the link
 * (PairingLink.swift in loopback-training-app), so its shape is a contract:
 * https://loopback.ardenlab.dev/connect/#server=…&user=…&code=…, each value
 * percent-encoded and all three there.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language.ts'
import { APP_SITE, checkPhoneAddress, onApplePhone, pairingLink } from '../src/lib/phonePairing.ts'

// The words these tests read are English.
beforeEach(() => setLanguageChoice('en'))

const LOCAL_ONLY = /only works on this computer/
const NOT_AN_ADDRESS = /starting with http:\/\/ or https:\/\//

// ── the link ──

test('the link has the shape the app reads', () => {
  assert.equal(
    pairingLink('https://training.example.com', 'abc123', 'zoe'),
    'https://loopback.ardenlab.dev/connect/#server=https%3A%2F%2Ftraining.example.com&user=zoe&code=abc123',
  )
})

test('the link is on the app site, and everything it carries sits after the #', () => {
  const link = new URL(pairingLink('http://192.168.1.20:8001', 'abc123', 'zoe'))
  assert.equal(link.origin + link.pathname, `${APP_SITE}connect/`)
  assert.equal(link.search, '')
  assert.equal(link.username, '')
  // Nothing of the server or the code is in what a browser would send to the site.
  assert.equal(link.href.split('#')[0], 'https://loopback.ardenlab.dev/connect/')
})

test('the app gets back the server, the account and the code as they went in', () => {
  const cases = [
    { server: 'http://192.168.1.20:8001', user: 'zoe', code: 'm3Xq_7-TzKp0' },
    { server: 'https://training.example.com/loopback', user: 'sam.r_2', code: 'a+b/c=d' },
    { server: 'http://[fd7a:115c:a1e0::1]:8001', user: 'zoë & co', code: 'a&b=c#d%20' },
  ]
  for (const { server, user, code } of cases) {
    const values = new URLSearchParams(new URL(pairingLink(server, code, user)).hash.slice(1))
    assert.deepEqual([...values.keys()], ['server', 'user', 'code'])
    assert.equal(values.get('server'), server)
    assert.equal(values.get('user'), user)
    assert.equal(values.get('code'), code)
  }
})

// ── the address ──

test('an address the phone can reach is used as typed', () => {
  assert.deepEqual(checkPhoneAddress('http://192.168.1.20:8001'), { url: 'http://192.168.1.20:8001', problem: null })
  assert.deepEqual(checkPhoneAddress('https://training.example.com'), { url: 'https://training.example.com', problem: null })
  assert.equal(checkPhoneAddress('http://homeserver.local:8001').url, 'http://homeserver.local:8001')
  assert.equal(checkPhoneAddress('http://100.101.102.103:8001').url, 'http://100.101.102.103:8001')
})

test('an address is tidied: no spaces around it, no slash at the end, nothing after the path', () => {
  assert.equal(checkPhoneAddress('  https://training.example.com  ').url, 'https://training.example.com')
  assert.equal(checkPhoneAddress('https://training.example.com/').url, 'https://training.example.com')
  assert.equal(checkPhoneAddress('https://training.example.com///').url, 'https://training.example.com')
  assert.equal(checkPhoneAddress('https://training.example.com/users?tab=1#top').url, 'https://training.example.com/users')
  assert.equal(checkPhoneAddress('HTTPS://Training.Example.com:443').url, 'https://training.example.com')
})

test('a server under a path keeps its path', () => {
  assert.equal(checkPhoneAddress('https://example.com/loopback/').url, 'https://example.com/loopback')
})

test('an empty address asks for one, naming the device', () => {
  assert.deepEqual(checkPhoneAddress(''), { url: null, problem: 'Enter the address the phone should connect to.' })
  assert.equal(checkPhoneAddress('   ').url, null)
  assert.match(checkPhoneAddress('', 'device').problem ?? '', /their device/)
})

test('something that is no web address asks for the full address', () => {
  for (const typed of ['homeserver', '192.168.1.20:8001', 'homeserver:8001', 'training.example.com', 'ftp://training.example.com', 'http://']) {
    const { url, problem } = checkPhoneAddress(typed)
    assert.equal(url, null, typed)
    assert.match(problem ?? '', NOT_AN_ADDRESS, typed)
  }
})

test('an address that means "this computer" is refused, however it is written', () => {
  const own = [
    'http://localhost:8001',
    'http://LOCALHOST:8001',
    'https://localhost',
    'http://127.0.0.1:8001',
    'http://127.0.1.1:8001',
    'http://0.0.0.0:8001',
    'http://[::1]:8001',
    'http://[::]:8001',
    // Other spellings of 127.0.0.1 and ::1.
    'http://127.1:8001',
    'http://2130706433:8001',
    'http://[0:0:0:0:0:0:0:1]:8001',
  ]
  for (const typed of own) {
    const { url, problem } = checkPhoneAddress(typed)
    assert.equal(url, null, typed)
    assert.match(problem ?? '', LOCAL_ONLY, typed)
  }
})

test('the refusal names the device that has to reach the server', () => {
  assert.match(checkPhoneAddress('http://localhost:8001').problem ?? '', /the phone can reach/)
  assert.match(checkPhoneAddress('http://localhost:8001', 'device').problem ?? '', /their device can reach/)
})

test('an address that only looks like this computer is let through', () => {
  for (const typed of ['http://localhost.example.com', 'http://128.0.0.1:8001', 'http://12.7.0.1', 'http://mylocalhost:8001']) {
    assert.equal(checkPhoneAddress(typed).problem, null, typed)
  }
})

// ── which device the dashboard is open on ──

function browserIs(userAgent: string, maxTouchPoints = 0) {
  Object.defineProperty(globalThis, 'navigator', { value: { userAgent, maxTouchPoints }, configurable: true })
}

test('an iPhone or iPad can open the app by a link, a computer or an Android phone cannot', () => {
  browserIs('Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1', 5)
  assert.equal(onApplePhone(), true)
  browserIs('Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1', 5)
  assert.equal(onApplePhone(), true)
  browserIs('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15')
  assert.equal(onApplePhone(), false)
  browserIs('Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36', 5)
  assert.equal(onApplePhone(), false)
})

test('an iPad that says it is a Mac is told apart by its touch screen', () => {
  browserIs('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15', 5)
  assert.equal(onApplePhone(), true)
})
