/** A text, and what is chosen in it. */
export interface Chosen {
  text: string
  start: number
  end: number
}

export interface Link {
  words: string
  address: string
}

const LINKS = /\[[^[\]\n]+\]\(https:\/\/[^\s()<>"]+\)/g
// As the survey shows them: nothing is bold across paragraphs.
const PIECES = new RegExp(`${LINKS.source}|\\*\\*(?!\\s)(?:(?!\\n\\s*\\n)[^])+?\\*\\*`, 'g')

function replaced({ text, start, end }: Chosen, by: string): Chosen {
  return { text: text.slice(0, start) + by + text.slice(end), start, end: start + by.length }
}

/** With nothing chosen: the word that is being written. */
function orWord(chosen: Chosen): Chosen {
  const { text, start, end } = chosen
  if (start !== end) return chosen
  const first = text.slice(0, start).search(/[\p{L}\p{N}]*$/u)
  return { text, start: first, end: end + text.slice(end).search(/[^\p{L}\p{N}]|$/u) }
}

/** Bold words and links are changed as a whole, also if only a part of them is chosen. */
function wholePieces({ text, start, end }: Chosen): Chosen {
  const wide = { text, start, end }
  for (const { index, 0: piece } of text.matchAll(PIECES)) {
    const after = index + piece.length
    if (index >= end || after <= start) continue
    wide.start = Math.min(wide.start, index)
    wide.end = Math.max(wide.end, after)
  }
  return wide
}

/** Makes what is chosen bold, or no longer bold if all of it is. */
export function bold(chosen: Chosen): Chosen {
  const wide = wholePieces(orWord(chosen))
  const before = wide.text.slice(wide.start, wide.end)
  const plain = before.replaceAll('**', '')
  const starred = plain
    .split(/(\n\s*\n)/)
    .map((paragraph) => paragraph.replace(/(\S[^]*?)(\s*)$/, '**$1**$2'))
    .join('')
  return replaced(wide, starred === before ? plain : starred)
}

/** The link that is chosen or being written in, and where it stands. */
export function linkAt(chosen: Chosen): { link: Link; at: Chosen } {
  const { text, start, end } = chosen
  for (const { index, 0: whole } of text.matchAll(LINKS)) {
    const at = { text, start: index, end: index + whole.length }
    if (start < at.start || end > at.end) continue
    const middle = whole.indexOf('](')
    return { link: { words: whole.slice(1, middle), address: whole.slice(middle + 2, -1) }, at }
  }
  const at = orWord(chosen)
  return { link: { words: text.slice(at.start, at.end), address: '' }, at }
}

/** A web address as it was typed or pasted, or nothing if it is none. Only secure ones. */
export function addressOf(typed: string): string | undefined {
  const written = typed.trim()
  const address = /^[a-z]+:/i.test(written) ? written : `https://${written}`
  if (!/^https:\/\/[^/?#\s]+\.[^/?#\s]/i.test(address) || !URL.canParse(address)) return undefined
  return new URL(address).href.replaceAll('(', '%28').replaceAll(')', '%29')
}

export function withLink(at: Chosen, { words, address }: Link): Chosen {
  const plain = words.replaceAll(/[[\]\s]+/g, ' ').trim()
  return replaced(at, `[${plain || address}](${address})`)
}
