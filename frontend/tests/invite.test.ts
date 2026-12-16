/*
 * The invitation link and the join form's checks (lib/invite.ts). The server
 * has the last word on a username (backend/app/invites.py: trimmed, lower
 * case, then 1 to 32 of a-z 0-9 . _ -); the form says the same thing first.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language.ts'
import {
  inviteCodeFrom,
  inviteLink,
  MIN_PASSWORD,
  normalizeUsername,
  suggestUsername,
  usernameProblem,
} from '../src/lib/invite.ts'

// The words these tests read are English.
beforeEach(() => setLanguageChoice('en'))

// ── the link ──

test('the link opens the join page with the code after the #', () => {
  assert.equal(inviteLink('https://training.example.com', 'abc123'), 'https://training.example.com/join#code=abc123')
  assert.equal(inviteLink('http://192.168.1.20:8001', 'abc123'), 'http://192.168.1.20:8001/join#code=abc123')
})

test('the code is in no part of the link a browser sends to the server', () => {
  const link = new URL(inviteLink('https://training.example.com', 'Zx_9-secret'))
  assert.equal(link.pathname, '/join')
  assert.equal(link.search, '')
  assert.equal(link.hash, '#code=Zx_9-secret')
})

test('the join page reads back the code the link was made with', () => {
  // As the server makes them, and with every character that means something in a link.
  for (const code of ['m3Xq_7-TzKp0', 'a+b/c=d', 'a&b=c#d', 'with space', '100%']) {
    const hash = new URL(inviteLink('https://training.example.com', code)).hash
    assert.equal(inviteCodeFrom(hash), code)
  }
})

test('an address without a code has none', () => {
  assert.equal(inviteCodeFrom(''), null)
  assert.equal(inviteCodeFrom('#'), null)
  assert.equal(inviteCodeFrom('#code='), null)
  assert.equal(inviteCodeFrom('#welcome'), null)
  assert.equal(inviteCodeFrom('#other=abc'), null)
})

test('the code is found with or without the # in front, and among other values', () => {
  assert.equal(inviteCodeFrom('code=abc123'), 'abc123')
  assert.equal(inviteCodeFrom('#from=mail&code=abc123'), 'abc123')
})

// ── the username ──

test('a username is stored trimmed and in lower case', () => {
  assert.equal(normalizeUsername('  Zoe '), 'zoe')
  assert.equal(normalizeUsername('SAM.R'), 'sam.r')
})

test('a plain username is fine', () => {
  for (const name of ['zoe', 'z', 'sam.rivera', 'sam_r-2', '007', 'a'.repeat(32)]) {
    assert.equal(usernameProblem(name), null, name)
  }
  // Capitals and spaces around it are taken off before it is stored, so they are no problem.
  assert.equal(usernameProblem('  Zoe '), null)
})

test('an empty username asks for one', () => {
  assert.match(usernameProblem('') ?? '', /pick a username/i)
  assert.match(usernameProblem('   ') ?? '', /pick a username/i)
})

test('a username over 32 characters says so', () => {
  assert.match(usernameProblem('a'.repeat(33)) ?? '', /32/)
})

test('a username with anything but letters, digits, dots, hyphens and underscores is refused', () => {
  for (const name of ['zoe rivera', 'zoë', 'zoe@home', 'zoe/rivera', 'zoe!', 'зоя', 'zoe\tr']) {
    assert.notEqual(usernameProblem(name), null, name)
  }
})

test('the shortest password is 8 characters, as on the server', () => {
  assert.equal(MIN_PASSWORD, 8)
})

// ── the suggestion ──

test('the suggested username is the first name, without accents, in lower case', () => {
  assert.equal(suggestUsername('Zoë Åkesson'), 'zoe')
  assert.equal(suggestUsername('Zoë Rivera'), 'zoe')
  assert.equal(suggestUsername('João Pedro'), 'joao')
  assert.equal(suggestUsername('  Sam  '), 'sam')
  assert.equal(suggestUsername('RENÉE'), 'renee')
})

test('the suggestion keeps what a username may hold and drops the rest', () => {
  assert.equal(suggestUsername('Jean-Luc Picard'), 'jean-luc')
  assert.equal(suggestUsername("O'Brien"), 'obrien')
  assert.equal(suggestUsername('j.doe'), 'j.doe')
  assert.equal(suggestUsername('Sam2'), 'sam2')
})

test('there is no suggestion without a name, or from a name with no letter a username may hold', () => {
  assert.equal(suggestUsername(null), '')
  assert.equal(suggestUsername(undefined), '')
  assert.equal(suggestUsername(''), '')
  assert.equal(suggestUsername('   '), '')
  assert.equal(suggestUsername('王伟'), '')
})

test('a suggestion is never longer than a username may be', () => {
  assert.equal(suggestUsername('Wolfeschlegelsteinhausenbergerdorff Senior'), 'wolfeschlegelsteinhausenbergerdo')
  assert.equal(suggestUsername('a'.repeat(50)).length, 32)
})

test('whatever is suggested is a username the form accepts', () => {
  const names = ['Zoë Åkesson', 'João Pedro', 'Jean-Luc Picard', "O'Brien", 'Søren Kierkegaard', 'Łukasz', 'Mary Ann', 'x'.repeat(40), '  Anne-Sophie  ']
  for (const name of names) {
    const suggestion = suggestUsername(name)
    assert.notEqual(suggestion, '', name)
    assert.equal(usernameProblem(suggestion), null, `${name} → ${suggestion}`)
  }
})
