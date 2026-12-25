import type { CSSProperties } from 'react'

import { position, scaleColour, scaleGradient, type ScaleName } from './scales'

export interface SliderProps {
  label: string
  min: number
  max: number
  step: number
  /** Null until the person has moved or tapped the slider. */
  value: number | null
  onChange: (value: number) => void
  low: string
  high: string
  /** Shows the colours the answer will have on the map. */
  scale?: ScaleName | undefined
}

function colours(at: number, scale: ScaleName | undefined): CSSProperties {
  const place = { '--at': at }
  if (!scale) return place as CSSProperties
  return {
    ...place,
    '--track': scaleGradient(scale),
    '--thumb-colour': scaleColour(scale, at),
  } as CSSProperties
}

/**
 * Starts in the middle and fills outwards. Tapping the middle counts as an answer, as does Enter or Space;
 * not touching it does not.
 */
export function Slider({ label, min, max, step, value, onChange, low, high, scale }: SliderProps) {
  const shown = value ?? (min + max) / 2
  const touch = (input: HTMLInputElement) => {
    onChange(Number(input.value))
  }
  return (
    <div
      className="ws-slider"
      data-touched={value !== null}
      data-scale={Boolean(scale)}
      style={colours(position(shown, min, max), scale)}
    >
      <div className="ws-slider-rail">
        <div className="ws-slider-track" />
        <input
          type="range"
          aria-label={label}
          aria-valuetext={value === null ? '–' : `${value} (${low} – ${high})`}
          min={min}
          max={max}
          step={step}
          value={shown}
          onChange={(event) => {
            touch(event.target)
          }}
          onClick={(event) => {
            touch(event.currentTarget)
          }}
          onKeyDown={(event) => {
            if (value !== null || (event.key !== 'Enter' && event.key !== ' ')) return
            event.preventDefault()
            touch(event.currentTarget)
          }}
        />
      </div>
      <div className="ws-slider-ends" aria-hidden>
        <span>{low}</span>
        <span>{high}</span>
      </div>
    </div>
  )
}
