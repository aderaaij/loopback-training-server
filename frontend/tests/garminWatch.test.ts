/*
 * The address handed to the app on a Garmin watch (lib/garminWatch.ts): only
 * https works there, and only one the phone can open.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { checkWatchAddress, watchHint } from '../src/lib/garminWatch.ts'
import { setLanguageChoice } from '../src/lib/language.ts'

// The words these tests read are English.
beforeEach(() => setLanguageChoice('en'))

test('an https address is used, without a slash at the end', () => {
  assert.deepEqual(checkWatchAddress(' https://training.example.com/ '), {
    url: 'https://training.example.com',
    problem: null,
  })
  assert.equal(checkWatchAddress('https://example.com:8443/loopback/').url, 'https://example.com:8443/loopback')
})

test('plain http, this computer and text that is no address are refused with a reason', () => {
  for (const [input, reason] of [
    ['http://training.example.com', /starts with https/],
    ['http://192.168.1.20:8001', /starts with https/],
    ['https://localhost:8001', /only works on this computer/],
    ['training.example.com', /full address/],
    ['', /Enter the address/],
  ] as const) {
    const { url, problem } = checkWatchAddress(input)
    assert.equal(url, null)
    assert.match(problem ?? '', reason)
  }
})

test('the hint says when an address only works on a network of your own', () => {
  assert.match(watchHint('https://server.tail1234.ts.net:8443'), /not been tested/)
  assert.match(watchHint('https://192.168.1.20'), /not been tested/)
  assert.match(watchHint('https://training.example.com'), /through Garmin Connect/)
})
