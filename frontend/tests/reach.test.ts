/*
 * What an address says about the network a device has to be on
 * (lib/reach.ts): the invitation dialog and the phone's QR dialog word their
 * advice by it.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language.ts'
import { canAsk, inviteNeeds, inviteNote, phoneHint, reachOf, separateSignIn } from '../src/lib/reach.ts'

// The words these tests read are English.
beforeEach(() => setLanguageChoice('en'))

const kindOf = (url: string) => reachOf(url)?.kind

test('a Tailscale name or address is on a tailnet', () => {
  assert.equal(kindOf('https://homeserver.tail1234.ts.net:8443'), 'tailnet')
  assert.equal(kindOf('https://HOMESERVER.Tail1234.TS.NET'), 'tailnet')
  // 100.64.0.0/10, from its first address to its last.
  assert.equal(kindOf('http://100.64.0.1:8001'), 'tailnet')
  assert.equal(kindOf('http://100.101.102.103:8001'), 'tailnet')
  assert.equal(kindOf('http://100.127.255.254:8001'), 'tailnet')
  assert.equal(kindOf('http://[fd7a:115c:a1e0::1234]:8001'), 'tailnet')
})

test('an address next to the Tailscale range is not on a tailnet', () => {
  assert.equal(kindOf('http://100.63.255.255:8001'), 'other')
  assert.equal(kindOf('http://100.128.0.1:8001'), 'other')
  assert.equal(kindOf('https://ts.net.example.com'), 'other')
})

test('a private address is on a network the device has to be on', () => {
  for (const url of [
    'http://10.0.0.5:8001',
    'http://172.16.0.1:8001',
    'http://172.31.255.254:8001',
    'http://192.168.1.20:8001',
    'http://169.254.10.10:8001',
    'http://homeserver.local:8001',
    'http://homeserver.lan:8001',
    'http://homeserver.home.arpa:8001',
    'http://homeserver.internal:8001',
  ]) {
    assert.equal(kindOf(url), 'private', url)
  }
})

test('an address next to a private range is not private', () => {
  for (const url of ['http://172.15.0.1', 'http://172.32.0.1', 'http://192.169.1.1', 'http://11.0.0.1', 'http://8.8.8.8']) {
    assert.equal(kindOf(url), 'other', url)
  }
})

test('a name is left alone, with or without a dot', () => {
  assert.equal(kindOf('https://training.example.com'), 'other')
  // A bare name is a machine at home as often as one on a tailnet.
  assert.equal(kindOf('http://homeserver:8001'), 'other')
})

test('the port is always given, the usual one when the address leaves it out', () => {
  assert.deepEqual(reachOf('https://training.example.com'), { kind: 'other', host: 'training.example.com', port: '443' })
  assert.deepEqual(reachOf('http://192.168.1.20'), { kind: 'private', host: '192.168.1.20', port: '80' })
  assert.equal(reachOf('http://192.168.1.20:8001')?.port, '8001')
  assert.equal(reachOf('https://homeserver.tail1234.ts.net:8443')?.port, '8443')
})

test('what is no web address has no reach', () => {
  for (const url of [null, undefined, '', 'homeserver', '192.168.1.20:8001', 'ftp://192.168.1.20']) {
    assert.equal(reachOf(url), null, String(url))
  }
})

// ── the address an assistant sends the athlete to ──

test('a sign-in address of its own is reported', () => {
  const signIn = separateSignIn('https://coach.example.com', 'http://192.168.1.20:8001', null)
  assert.deepEqual(signIn, { kind: 'other', host: 'coach.example.com', port: '443' })
})

test('a sign-in address that is one of the known addresses is not separate', () => {
  assert.equal(separateSignIn('https://training.example.com', 'https://training.example.com'), null)
  assert.equal(separateSignIn('https://training.example.com', 'http://192.168.1.20:8001', 'https://training.example.com'), null)
  // The same address, written another way.
  assert.equal(separateSignIn('https://Training.Example.com:443', 'https://training.example.com'), null)
})

test('the same host on another port is another address', () => {
  assert.equal(separateSignIn('https://homeserver.tail1234.ts.net', 'https://homeserver.tail1234.ts.net:8443')?.port, '443')
})

test('no sign-in address, none to report', () => {
  assert.equal(separateSignIn(null, 'https://training.example.com'), null)
  assert.equal(separateSignIn(undefined), null)
  assert.equal(separateSignIn('not an address', 'https://training.example.com'), null)
})

// ── what the dialogs say ──

test('a public address needs nothing said about it', () => {
  assert.deepEqual(inviteNeeds(reachOf('https://training.example.com'), null), [])
  assert.deepEqual(inviteNeeds(null, null), [])
})

test('a private address needs the device on that network, and names host and port', () => {
  const needs = inviteNeeds(reachOf('http://192.168.1.20:8001'), null)
  assert.equal(needs.length, 1)
  assert.match(needs[0].body, /192\.168\.1\.20 on port 8001/)
})

test('a tailnet address needs Tailscale, a place on the tailnet, and access to host and port', () => {
  const needs = inviteNeeds(reachOf('https://homeserver.tail1234.ts.net:8443'), null)
  assert.equal(needs.length, 3)
  assert.match(needs[0].lead, /Tailscale/)
  assert.match(needs[2].lead, /homeserver\.tail1234\.ts\.net on port 8443/)
})

test('a tailnet address with a sign-in address of its own needs access to that too', () => {
  const needs = inviteNeeds(reachOf('https://homeserver.tail1234.ts.net:8443'), reachOf('https://homeserver.tail1234.ts.net'))
  assert.equal(needs.length, 4)
  assert.match(needs[3].lead, /homeserver\.tail1234\.ts\.net on port 443/)
})

test('the hint under the phone address fits the kind of address', () => {
  const tailnet = phoneHint(reachOf('http://100.101.102.103:8001'))
  assert.match(tailnet, /Tailscale/)
  assert.match(tailnet, /100\.101\.102\.103 on port 8001/)
  const home = phoneHint(reachOf('http://192.168.1.20:8001'))
  assert.match(home, /private address/)
  assert.doesNotMatch(home, /Tailscale/)
  const open = phoneHint(reachOf('https://training.example.com'))
  assert.doesNotMatch(open, /Tailscale|private address/)
  assert.equal(phoneHint(null), open)
})

test('the note sent with an invitation says what the address asks of the person, and ends where the link goes', () => {
  const until = '17 DEC'
  const tailnet = inviteNote(reachOf('https://homeserver.tail1234.ts.net:8443'), until).split('\n')
  assert.deepEqual(tailnet.filter((line) => /^\d\./.test(line)).map((line) => line.slice(0, 2)), ['1.', '2.', '3.'])
  assert.match(tailnet.join('\n'), /Tailscale/)
  const home = inviteNote(reachOf('http://192.168.1.20:8001'), until)
  assert.match(home, /private network/)
  assert.doesNotMatch(home, /Tailscale/)
  const open = inviteNote(reachOf('https://training.example.com'), until)
  assert.doesNotMatch(open, /Tailscale|private network/)
  for (const note of [tailnet.join('\n'), home, open]) {
    assert.match(note, /^You are invited to Loopback/)
    const last = note.split('\n').at(-1) ?? ''
    assert.match(last, /until 17 DEC/)
    assert.match(last, /:$/)
  }
})

// ── whether this page may ask another address ──

test('a page on https cannot ask a plain http address, every other pair can', () => {
  const pageOn = (protocol: string) =>
    Object.defineProperty(globalThis, 'window', { value: { location: { protocol } }, configurable: true })
  pageOn('https:')
  assert.equal(canAsk('http://192.168.1.20:8001'), false)
  assert.equal(canAsk('https://training.example.com'), true)
  pageOn('http:')
  assert.equal(canAsk('http://192.168.1.20:8001'), true)
  assert.equal(canAsk('https://training.example.com'), true)
})
