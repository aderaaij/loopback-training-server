/*
 * The setup text the dashboard hands out for each AI client
 * (lib/coachSetup.ts). People paste it as it is, so what matters is that it
 * parses, carries the address, and carries the token exactly where the
 * dialog says it does.
 */
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { setLanguageChoice } from '../src/lib/language.ts'
import { buildCoachSetup, claudeConnectorLink, COACH_CLIENTS, coachUrl, signsIn } from '../src/lib/coachSetup.ts'

// The words these tests read are English.
beforeEach(() => setLanguageChoice('en'))

const URL_ = 'https://training.example.com/mcp'
const TOKEN = 'tapi_test-token_123'

test('the coach endpoint is /mcp on the address the dashboard is open at', () => {
  assert.equal(coachUrl('https://training.example.com'), 'https://training.example.com/mcp')
  assert.equal(coachUrl('http://192.168.1.20:8001/'), 'http://192.168.1.20:8001/mcp')
  assert.equal(coachUrl('https://training.example.com//'), 'https://training.example.com/mcp')
})

test('every client offered has setup steps', () => {
  for (const { id, label } of COACH_CLIENTS) {
    const setup = buildCoachSetup(id, URL_, TOKEN)
    assert.ok(setup.steps.length > 0, label)
    assert.ok(label.trim().length > 0)
  }
  assert.equal(new Set(COACH_CLIENTS.map((client) => client.id)).size, COACH_CLIENTS.length)
})

test('the token is in the text to paste exactly when the dialog is told it is', () => {
  for (const { id } of COACH_CLIENTS) {
    const setup = buildCoachSetup(id, URL_, TOKEN)
    assert.equal(setup.snippet?.includes(TOKEN) ?? false, setup.snippetHasToken, id)
  }
})

test('a client that signs in for itself is given no token anywhere', () => {
  for (const { id } of COACH_CLIENTS.filter((client) => signsIn(client.id))) {
    const setup = buildCoachSetup(id, URL_, TOKEN)
    assert.equal(setup.signIn, true, id)
    assert.equal(JSON.stringify(setup).includes(TOKEN), false, id)
  }
  assert.deepEqual(COACH_CLIENTS.filter((client) => signsIn(client.id)).map((client) => client.id), ['claude'])
})

test('Claude gets the address to paste and a link that fills in its connector form', () => {
  const setup = buildCoachSetup('claude', URL_, TOKEN)
  assert.equal(setup.snippet, URL_)
  assert.equal(setup.openLink?.href, claudeConnectorLink(URL_))
  const link = new URL(claudeConnectorLink('http://192.168.1.20:8001/mcp?a=1&b=2'))
  assert.equal(link.origin + link.pathname, 'https://claude.ai/customize/connectors')
  assert.equal(link.searchParams.get('modal'), 'add-custom-connector')
  assert.equal(link.searchParams.get('connectorName'), 'Loopback')
  assert.equal(link.searchParams.get('connectorUrl'), 'http://192.168.1.20:8001/mcp?a=1&b=2')
})

test('Claude Desktop is set up by the extension, with nothing to paste but the token', () => {
  const setup = buildCoachSetup('claude-desktop', URL_, TOKEN)
  assert.equal(setup.extension, true)
  assert.equal(setup.snippet, null)
  assert.equal(JSON.stringify(setup).includes(TOKEN), false)
})

test('the Claude Code command is one line, for any shell, with address and token', () => {
  const { snippet } = buildCoachSetup('claude-code', URL_, TOKEN)
  assert.ok(snippet)
  assert.equal(snippet.includes('\n'), false)
  assert.equal(snippet.includes('\\'), false)
  assert.match(snippet, /^claude mcp add training /)
  assert.match(snippet, /--scope user/)
  assert.match(snippet, /--transport http https:\/\/training\.example\.com\/mcp /)
  assert.ok(snippet.endsWith(`--header "Authorization: Bearer ${TOKEN}"`))
})

test('the Cursor block is JSON with the address and the token as a bearer header', () => {
  const config = JSON.parse(buildCoachSetup('cursor', URL_, TOKEN).snippet ?? '')
  assert.deepEqual(config, { mcpServers: { training: { url: URL_, headers: { Authorization: `Bearer ${TOKEN}` } } } })
})

test('the VS Code block is JSON that asks for the token instead of holding it', () => {
  const config = JSON.parse(buildCoachSetup('vscode', URL_, TOKEN).snippet ?? '')
  assert.equal(config.servers.training.type, 'http')
  assert.equal(config.servers.training.url, URL_)
  // The header refers to an input, and that input is declared, as a password.
  const header: string = config.servers.training.headers.Authorization
  const asked = /^Bearer \$\{input:([\w-]+)\}$/.exec(header)?.[1]
  assert.ok(asked, header)
  assert.deepEqual(
    config.inputs.map((input: { id: string; password: boolean }) => [input.id, input.password]),
    [[asked, true]],
  )
})

test('any other client gets the address and the header in words', () => {
  const { snippet } = buildCoachSetup('other', URL_, TOKEN)
  assert.ok(snippet?.includes(URL_))
  assert.ok(snippet?.includes(`Authorization: Bearer ${TOKEN}`))
})
