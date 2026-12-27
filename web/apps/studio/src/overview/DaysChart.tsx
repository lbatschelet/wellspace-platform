import { studioLanguage } from '@wellspace/words'
import { useState } from 'react'

import { t } from '../words'
import type { Span } from './days'

export function formatDay(day: string): string {
  return new Date(day).toLocaleDateString(`${studioLanguage()}-CH`, { dateStyle: 'medium', timeZone: 'UTC' })
}

function nameOfSpan({ first, last }: Span): string {
  if (first === last) return formatDay(first)
  return t('{first} to {last}', { first: formatDay(first), last: formatDay(last) })
}

/**
 * One bar per day or week. The line above it says the number of the one that is pointed at, or the highest.
 * Needs at least one. The table below it says the same to those who cannot see it.
 */
export function DaysChart({ spans }: { spans: readonly Span[] }) {
  const [pointed, setPointed] = useState<Span | null>(null)
  const highest = spans.reduce((best, span) => (span.answers > best.answers ? span : best))
  const ends = spans.filter((_, index) => index === 0 || index === spans.length - 1)
  const shown = pointed ?? highest
  const values = { answers: shown.answers, when: nameOfSpan(shown) }
  return (
    <figure className="days-chart">
      <figcaption>
        {pointed ? t('{when}: {answers} answers', values) : t('Most on {when}: {answers} answers', values)}
      </figcaption>
      <div
        className="days-bars"
        aria-hidden
        onPointerLeave={({ pointerType }) => {
          // A finger leaves at once, before anybody has read the number.
          if (pointerType !== 'touch') setPointed(null)
        }}
      >
        {spans.map((span) => (
          <div
            key={span.first}
            data-span={span.first}
            onPointerEnter={() => {
              setPointed(span)
            }}
          >
            <i style={{ height: `${(span.answers / highest.answers) * 100}%` }} />
          </div>
        ))}
      </div>
      <p className="days-ends">
        {ends.map(({ first, last }, index) => (
          <span key={first}>{formatDay(index === 0 ? first : last)}</span>
        ))}
      </p>
    </figure>
  )
}
