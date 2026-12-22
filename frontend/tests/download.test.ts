/*
 * Receiving a big file (lib/download.ts): every byte arrives once and in
 * order, the reader hears how far it is, and a connection that breaks is an
 * error and never a shorter file.
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fileNameOf, receive } from '../src/lib/download.ts'

const MB = 1024 * 1024

function answer(chunks: number[], breaks = false): Response {
  let i = 0
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      if (i < chunks.length) {
        controller.enqueue(new Uint8Array(chunks[i]).fill(i + 1))
        i += 1
      } else if (breaks) controller.error(new TypeError('network error'))
      else controller.close()
    },
  })
  return new Response(body, {
    headers: {
      'Content-Type': 'application/zip',
      'Content-Disposition': 'attachment; filename="loopback-export-2026-12-01.zip"',
    },
  })
}

test('the file is whole and in order past the point where chunks are folded', async () => {
  const sizes = [3 * MB, 6 * MB, 1, 9 * MB, 2 * MB]
  const heard: number[] = []
  const blob = await receive(answer(sizes), (n) => heard.push(n))

  assert.equal(blob.type, 'application/zip')
  assert.equal(blob.size, 20 * MB + 1)
  const bytes = new Uint8Array(await blob.arrayBuffer())
  let at = 0
  sizes.forEach((size, i) => {
    assert.equal(bytes[at], i + 1)
    assert.equal(bytes[at + size - 1], i + 1)
    at += size
  })
  assert.deepEqual(heard, [...heard].sort((a, b) => a - b))
  assert.equal(heard.at(-1), blob.size)
})

test('a connection that breaks is an error', async () => {
  await assert.rejects(receive(answer([MB], true), () => {}), TypeError)
})

test('an empty answer is an empty file', async () => {
  assert.equal((await receive(new Response(null), () => {})).size, 0)
})

test('the file is called what the server calls it', () => {
  assert.equal(fileNameOf(answer([]), 'x.zip'), 'loopback-export-2026-12-01.zip')
  assert.equal(fileNameOf(new Response(null), 'x.zip'), 'x.zip')
})
