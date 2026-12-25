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
}

/** Starts in the middle. Tapping the middle counts as an answer, not touching it does not. */
export function Slider({ label, min, max, step, value, onChange, low, high }: SliderProps) {
  const shown = value ?? (min + max) / 2
  const touch = (input: HTMLInputElement) => {
    onChange(Number(input.value))
  }
  return (
    <div className="ws-slider" data-touched={value !== null}>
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
      />
      <div className="ws-slider-ends" aria-hidden>
        <span>{low}</span>
        <span>{high}</span>
      </div>
    </div>
  )
}
