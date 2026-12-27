import { type CSSProperties, type PointerEvent, useId, useRef, useState } from 'react'

import { Icon } from './Icon'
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
  /** What to do. Stands above the scale until there is an answer. */
  hint?: string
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

/** Where a finger is between the two ends, from 0 to 1. The middle of the handle goes there. */
function under({ currentTarget: input, clientX }: PointerEvent<HTMLInputElement>): number {
  const { left, width } = input.getBoundingClientRect()
  const thumb = parseFloat(getComputedStyle(input).getPropertyValue('--thumb'))
  return Math.min(1, Math.max(0, (clientX - left - thumb / 2) / (width - thumb)))
}

/**
 * Lets the handle follow the finger, also between the steps. Only letting go gives an answer, on the nearest
 * step. The browser would jump from step to step, and would take a tap beside the middle for the middle.
 */
function useFinger({ min, max, onChange }: Pick<SliderProps, 'min' | 'max' | 'onChange'>) {
  const down = useRef(false)
  const [at, setAt] = useState<number | null>(null)
  const lift = () => {
    down.current = false
    setAt(null)
  }
  const handlers = {
    onPointerDown: (event: PointerEvent<HTMLInputElement>) => {
      down.current = true
      event.currentTarget.setPointerCapture(event.pointerId)
    },
    onPointerMove: (event: PointerEvent<HTMLInputElement>) => {
      if (down.current) setAt(under(event))
    },
    onPointerUp: (event: PointerEvent<HTMLInputElement>) => {
      const input = event.currentTarget
      // The browser rounds what it is given to the steps.
      input.value = String(min + under(event) * (max - min))
      lift()
      onChange(Number(input.value))
    },
    // The finger scrolls the page instead.
    onPointerCancel: lift,
  }
  return { at, down, handlers }
}

function Hint({ id, children }: { id: string; children: string }) {
  return (
    <p className="ws-slider-hint" id={id}>
      <Icon name="tap" />
      {children}
    </p>
  )
}

/** The browser always wants a value. */
const standsAt = ({ value, min, max }: SliderProps) => value ?? (min + max) / 2

const inWords = ({ value, low, high }: SliderProps) => (value === null ? '–' : `${value} (${low} – ${high})`)

/**
 * Shows no handle before the first tap, because people tend to leave their answer near one. Fills from the
 * middle outwards. Tapping the middle counts as an answer, as does Enter or Space; not touching it does not.
 */
export function Slider(props: SliderProps) {
  const { label, min, max, step, value, onChange, low, high, hint, scale, resting = false } = props
  const hintId = useId()
  const finger = useFinger(props)
  const shown = standsAt(props)
  const touched = value !== null || finger.at !== null
  const touch = (input: HTMLInputElement) => {
    if (!finger.down.current) onChange(Number(input.value))
  }
  return (
    <div
      className="ws-slider"
      data-touched={touched}
      data-held={finger.at !== null}
      data-scale={Boolean(scale)}
      style={colours(finger.at ?? position(shown, min, max), scale)}
    >
      {hint && <Hint id={hintId}>{hint}</Hint>}
      <div className="ws-slider-rail">
        <div className="ws-slider-track" />
        {(resting || touched) && <div className="ws-slider-handle" />}
        <input
          type="range"
          aria-label={label}
          aria-describedby={hint && hintId}
          aria-valuetext={inWords(props)}
          min={min}
          max={max}
          step={step}
          value={shown}
          {...finger.handlers}
          onChange={(event) => {
            touch(event.target)
          }}
          // Screen readers click without a finger. After a finger this says the same once more.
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
