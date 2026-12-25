const LINK = /(https:\/\/[^\s<>"]*[^\s<>".,;:!?)])/

/** An owner's text: paragraphs, and web addresses as links. On shared tablets nothing leads away. */
export function Prose({ text, links }: { text: string; links: boolean }) {
  return text.split(/\n\s*\n/).map((paragraph, i) => (
    <p key={i} className="prose">
      {paragraph.split(LINK).map((part, j) =>
        links && LINK.test(part) ? (
          <a key={j} href={part} target="_blank" rel="noreferrer">
            {part}
          </a>
        ) : (
          part
        ),
      )}
    </p>
  ))
}
