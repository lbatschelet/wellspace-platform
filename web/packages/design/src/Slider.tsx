import type { CSSProperties, MouseEvent } from 'react'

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
  /** Shows a handle in the middle from the start. Only where the middle is what counts without a touch. */
  resting?: boolean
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
 * The value under the finger. The browser alone would take the middle for a tap beside it: its handle is
 * there already, though nobody sees it. It still rounds to the steps.
 */
function tapped({ currentTarget: input, clientX }: MouseEvent<HTMLInputElement>, min: number, max: number) {
  const { left, width } = input.getBoundingClientRect()
  const thumb = parseFloat(getComputedStyle(input).getPropertyValue('--thumb'))
  const at = (clientX - left - thumb / 2) / (width - thumb)
  input.value = String(min + at * (max - min))
  return Number(input.value)
}

/**
 * Shows no handle before the first tap, because people tend to leave their answer near one. Fills from the
 * middle outwards. Tapping the middle counts as an answer, as does Enter or Space; not touching it does not.
 */
export function Slider(props: SliderProps) {
  const { label, min, max, step, value, onChange, low, high, scale, resting = false } = props
  const shown = value ?? (min + max) / 2
  const touch = (input: HTMLInputElement) => {
    onChange(Number(input.value))
  }
  return (
    <div
      className="ws-slider"
      data-touched={value !== null}
      data-handle={resting || value !== null}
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
            // Without a pointer there is no spot: a screen reader clicks too.
            if (value !== null || resting || event.detail === 0) touch(event.currentTarget)
            else onChange(tapped(event, min, max))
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
