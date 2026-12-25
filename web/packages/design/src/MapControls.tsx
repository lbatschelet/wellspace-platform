import { type ReactNode, useId } from 'react'

import { Icon } from './Icon'

/** The white tray that holds controls floating above the 3D place. */
export function Tray({ direction = 'row', children }: { direction?: 'row' | 'column'; children: ReactNode }) {
  return (
    <div className="ws-tray" data-direction={direction}>
      {children}
    </div>
  )
}

/** A project's name in the way of feelvonRoll and wohlOpti: a light first part, a bold second. */
export function Wordmark({ light, bold }: { light: string; bold: string }) {
  return (
    <span className="ws-wordmark">
      <em>{light}</em>
      {bold}
    </span>
  )
}

export interface SegmentsProps<Value extends string> {
  label: string
  options: readonly { value: Value; label: string }[]
  value: Value
  onChange: (value: Value) => void
  /** A column for floors: give the top floor first. */
  direction?: 'row' | 'column'
}

/** Switches between a few views, such as floors. */
export function Segments<Value extends string>(props: SegmentsProps<Value>) {
  const { label, options, value, onChange, direction = 'row' } = props
  const name = useId()
  return (
    <fieldset className="ws-segments" data-direction={direction}>
      <legend className="ws-hidden">{label}</legend>
      {options.map((option) => (
        <label key={option.value} className="ws-segment" data-checked={option.value === value}>
          <input
            type="radio"
            name={name}
            checked={option.value === value}
            onChange={() => {
              onChange(option.value)
            }}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  )
}

export interface LanguagePickerProps {
  label: string
  languages: readonly { code: string; name: string }[]
  value: string
  onChange: (code: string) => void
}

/** Shows the short code, and opens the phone's own list with the full names. */
export function LanguagePicker({ label, languages, value, onChange }: LanguagePickerProps) {
  return (
    <span className="ws-language">
      <span aria-hidden>{value.toUpperCase()}</span>
      <Icon name="chevronDown" />
      <select
        aria-label={label}
        value={value}
        onChange={(event) => {
          onChange(event.target.value)
        }}
      >
        {languages.map(({ code, name }) => (
          <option key={code} value={code} lang={code}>
            {name}
          </option>
        ))}
      </select>
    </span>
  )
}
