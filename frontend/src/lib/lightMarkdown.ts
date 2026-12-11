/**
 * The little Markdown the coach's analysis of a run may use, and nothing
 * more: paragraphs, `**bold**`, `*italic*` and `- ` bullet lines. The phone
 * app shows the same subset, so the two read alike.
 *
 * This only splits the text up; the screen turns the pieces into elements.
 * So there is no Markdown dependency and no HTML is ever built from the text:
 * whatever else it holds (a heading, a link, a tag) shows as written.
 */

export interface Span {
  text: string
  bold?: boolean
  italic?: boolean
}

export interface Block {
  /** A paragraph (its lines are line breaks) or a list (its lines are items). */
  kind: 'paragraph' | 'list'
  lines: Span[][]
}

const BULLET = /^\s*- +/
// `**bold**` before `*italic*`; neither spans a line, and an italic needs
// text right inside its stars so "5 * 3" and a lone star stay as written.
// A star with a letter or a digit on its outer side is not an italic's
// either: "4*1 km and then 3*2 km" would otherwise lose both stars and read
// "41 km and then 32 km".
const INLINE =
  /\*\*([^*\n]+?)\*\*|(?<![\p{L}\p{N}])\*([^*\s](?:[^*\n]*?[^*\s])?)\*(?![\p{L}\p{N}])/gu

export function parseInline(line: string): Span[] {
  const spans: Span[] = []
  let last = 0
  for (const m of line.matchAll(INLINE)) {
    if (m.index > last) spans.push({ text: line.slice(last, m.index) })
    spans.push(m[1] !== undefined ? { text: m[1], bold: true } : { text: m[2], italic: true })
    last = m.index + m[0].length
  }
  if (last < line.length) spans.push({ text: line.slice(last) })
  return spans
}

export function parseLightMarkdown(text: string): Block[] {
  const blocks: Block[] = []
  let open: Block | null = null
  for (const raw of text.replace(/\r\n?/g, '\n').split('\n')) {
    const line = raw.trimEnd()
    if (line.trim() === '') {
      // An empty line ends whatever was open.
      open = null
      continue
    }
    const bullet = BULLET.test(line)
    const kind = bullet ? 'list' : 'paragraph'
    if (!open || open.kind !== kind) {
      open = { kind, lines: [] }
      blocks.push(open)
    }
    open.lines.push(parseInline(bullet ? line.replace(BULLET, '') : line.trimStart()))
  }
  return blocks
}
