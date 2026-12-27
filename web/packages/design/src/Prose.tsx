import { Fragment, type ReactNode } from 'react'

const BOLD = /\*\*(\S|\S[^]*?\S)\*\*/
const LINK = /\[([^[\]\n]+)\]\((https:\/\/[^\s()<>"]+)\)/
const ADDRESS = /https:\/\/[^\s<>"]*[^\s<>".,;:!?)*]/
const FORMATTED = new RegExp(`${BOLD.source}|${LINK.source}|${ADDRESS.source}`)

function Link({ address, links, children }: { address: string; links: boolean; children?: ReactNode }) {
  if (!links) return children ? <>{[children, ` (${address})`]}</> : address
  return (
    <a href={address} target="_blank" rel="noreferrer">
      {children ?? address}
    </a>
  )
}

/** The text with its first formatted piece, and what follows it likewise. */
function pieces(text: string, links: boolean): ReactNode[] {
  const shown: ReactNode[] = []
  let rest = text
  for (let found = FORMATTED.exec(rest); found; found = FORMATTED.exec(rest)) {
    const [whole, bold, words, to] = found
    shown.push(rest.slice(0, found.index))
    if (bold) shown.push(<strong>{pieces(bold, links)}</strong>)
    else shown.push(<Link links={links} address={to ?? whole} children={words} />)
    rest = rest.slice(found.index + whole.length)
  }
  return [...shown, rest].map((piece, i) => <Fragment key={i}>{piece}</Fragment>)
}

export interface ProseProps {
  /** Paragraphs with an empty line between them, **bold** words, and [words](https://…) that lead somewhere. */
  text: string
  /** Without it nothing leads away, and the addresses can be read. */
  links: boolean
}

/** A longer text by an owner. Whatever else is written in it stays text: no code, no pictures. */
export function Prose({ text, links }: ProseProps) {
  return text
    .split(/\n\s*\n/)
    .filter((paragraph) => paragraph.trim())
    .map((paragraph, i) => (
      <p key={i} className="ws-prose">
        {pieces(paragraph, links)}
      </p>
    ))
}
