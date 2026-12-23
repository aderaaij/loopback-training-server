/**
 * Loading a part of the dashboard that is not in its first file: a screen, a
 * language, the map.
 *
 * Every build names its files after their content, so a tab left open over an
 * upgrade asks for a file the server no longer has. The cure is the new page,
 * and it is fetched without asking, but only when both hold:
 *
 *   - the server's page now starts from another file than this tab did. Without
 *     that the cause is something else (no network, a server that is down), and
 *     reloading would swap a working page for the browser's error page;
 *   - this tab has not reloaded away from this same build before. A build is
 *     left once at most, so a stale copy of the page somewhere on the way, or
 *     two servers behind one address, cannot send it round in circles.
 *
 * In every other case the load fails with a ChunkError, which ChunkBoundary
 * (components/ChunkBoundary.tsx) shows in place of the part that is missing.
 */
const KEY = 'loopback.reloadedFrom'

export class ChunkError extends Error {}

/** The address of the script a page starts from, as its HTML gives it. */
export function entryOf(html: string): string | null {
  const tag = html.match(/<script\b[^>]*\btype="module"[^>]*>/)?.[0]
  return tag?.match(/\bsrc="([^"]+)"/)?.[1] ?? null
}

/** Whether to leave this build for the server's, noting that it was done. */
async function leaveBuild(): Promise<boolean> {
  try {
    const here = document.querySelector('script[type=module][src]')?.getAttribute('src')
    const response = await fetch('/', { cache: 'no-store' })
    const there = response.ok ? entryOf(await response.text()) : null
    if (!here || !there || here === there) return false
    const left: string[] = JSON.parse(sessionStorage.getItem(KEY) ?? '[]')
    if (left.includes(here)) return false
    // Before the reload, and when it cannot be kept there is none.
    sessionStorage.setItem(KEY, JSON.stringify([...left, here]))
    return true
  } catch {
    return false
  }
}

// Shared, so files that go missing together are one question and one reload.
let leaving: Promise<boolean> | null = null

async function leaveOnce(): Promise<boolean> {
  const left = await leaveBuild()
  if (left) window.location.reload()
  else leaving = null // asked again for the next file
  return left
}

export async function loadChunk<T>(load: () => Promise<T>): Promise<T> {
  try {
    return await load()
  } catch (cause) {
    if (await (leaving ??= leaveOnce())) {
      // The page is on its way out; nothing should be drawn until it is gone.
      return new Promise<never>(() => {})
    }
    throw new ChunkError('A part of the dashboard could not be loaded', { cause })
  }
}
