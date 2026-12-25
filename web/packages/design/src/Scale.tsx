import type { CSSProperties } from 'react'

import { scaleColour, scaleGradient, type ScaleName } from './scales'

export interface ScaleProps {
  /** What the colours stand for, such as the question. */
  label: string
  scale: ScaleName
  low: string
  high: string
  /** Marks one answer, from 0 (low end) to 1 (high end). Without it, this is the legend of the map. */
  at?: number
}

/** The colours of the answers with their two ends: a legend, or one answer to read. */
export function Scale({ label, scale, low, high, at }: ScaleProps) {
  const mark = at === undefined ? '' : ` ${Math.round(at * 100)} / 100.`
  return (
    <div className="ws-scale" role="img" aria-label={`${label}.${mark} ${low} – ${high}`}>
      <div className="ws-scale-bar" style={{ background: scaleGradient(scale) }}>
        {at !== undefined && (
          <span
            className="ws-scale-value"
            style={{ '--at': at, '--thumb-colour': scaleColour(scale, at) } as CSSProperties}
          />
        )}
      </div>
      <div className="ws-slider-ends">
        <span>{low}</span>
        <span>{high}</span>
      </div>
    </div>
  )
}
