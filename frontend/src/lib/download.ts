// Receiving a big file behind the bearer token. A plain link cannot send the
// token, so the browser's own download is not available and the page has to
// take the bytes in itself.

// What is gathered in the page's own memory before it is handed over.
const FOLD_BYTES = 8 * 1024 * 1024
const REPORT_BYTES = 256 * 1024

/**
 * The body as a Blob, saying how much has arrived along the way.
 *
 * Years of runs can be hundreds of megabytes. Kept as a list of chunks until
 * the end they would all sit in the page's memory; a Blob is the browser's to
 * store, and it can put a large one on disk. So the chunks are folded into one
 * every few megabytes. A connection that breaks makes this throw: the server
 * sends no size, and cuts the connection when it cannot finish.
 */
export async function receive(res: Response, onBytes: (total: number) => void): Promise<Blob> {
  const type = res.headers.get('Content-Type') ?? ''
  let blob = new Blob([], { type })
  if (!res.body) return blob

  const reader = res.body.getReader()
  let chunks: Uint8Array<ArrayBuffer>[] = []
  let held = 0
  let total = 0
  let reported = 0
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    chunks.push(value)
    held += value.byteLength
    total += value.byteLength
    if (held >= FOLD_BYTES) {
      blob = new Blob([blob, ...chunks], { type })
      chunks = []
      held = 0
    }
    if (total - reported >= REPORT_BYTES) {
      reported = total
      onBytes(total)
    }
  }
  onBytes(total)
  return new Blob([blob, ...chunks], { type })
}

/** The name the server gave the file. */
export function fileNameOf(res: Response, fallback: string): string {
  return /filename="([\w.-]+)"/.exec(res.headers.get('Content-Disposition') ?? '')?.[1] ?? fallback
}

/** Hands a file to the browser, which puts it with the other downloads. */
export function saveFile(blob: Blob, name: string) {
  const href = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = href
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  // Not at once: the browser reads the blob after the click returns.
  setTimeout(() => URL.revokeObjectURL(href), 60_000)
}
