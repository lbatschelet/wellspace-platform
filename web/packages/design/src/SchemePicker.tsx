import { type CSSProperties, useId } from 'react'

import { Icon } from './Icon'
import { type Scheme, schemeFrom, schemeStyle } from './scheme'

export interface SchemePickerProps {
  label: string
  /** Ready schemes with their names. */
  schemes: readonly (Scheme & { label: string })[]
  /** Names the field for a colour of one's own. */
  customLabel: string
  value: Scheme
  onChange: (scheme: Scheme) => void
}

const same = (one: Scheme, other: Scheme) => one.field === other.field && one.onField === other.onField

/** Chooses the colours of a project: a ready pair, or any colour, which gets readable text by itself. */
export function SchemePicker({ label, schemes, customLabel, value, onChange }: SchemePickerProps) {
  const name = useId()
  const custom = !schemes.some((scheme) => same(scheme, value))
  return (
    <fieldset className="ws-schemes">
      <legend className="ws-hidden">{label}</legend>
      {schemes.map(({ label: title, field, onField }) => {
        const scheme = { field, onField }
        return (
          <label
            key={title}
            className="ws-swatch"
            title={title}
            data-checked={same(scheme, value)}
            style={schemeStyle(scheme) as CSSProperties}
          >
            <input
              type="radio"
              name={name}
              aria-label={title}
              checked={same(scheme, value)}
              onChange={() => {
                onChange(scheme)
              }}
            />
          </label>
        )
      })}
      <label
        className="ws-swatch"
        title={customLabel}
        data-custom
        data-checked={custom}
        style={schemeStyle(value) as CSSProperties}
      >
        {!custom && <Icon name="palette" />}
        <input
          type="color"
          aria-label={customLabel}
          value={value.field}
          onChange={(event) => {
            onChange(schemeFrom(event.target.value))
          }}
        />
      </label>
    </fieldset>
  )
}
