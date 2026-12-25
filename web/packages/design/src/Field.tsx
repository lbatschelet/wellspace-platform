import { type ReactNode, useId } from 'react'

import { Icon } from './Icon'

export interface FieldProps {
  label: string
  help?: string | undefined
  error?: string | undefined
  required?: boolean
  /** Read out in place of the star, such as "required". */
  requiredLabel?: string
  /** Large for a survey question, normal for a setting. */
  size?: 'normal' | 'large'
  children: ReactNode
}

function Required({ label }: { label: string | undefined }) {
  return (
    <>
      <span className="ws-field-star" aria-hidden>
        {' *'}
      </span>
      {label && <span className="ws-hidden"> ({label})</span>}
    </>
  )
}

/** A question or setting: its name, a hint, the control, and what is wrong with it. */
export function Field(props: FieldProps) {
  const { label, help, error, required = false, requiredLabel, size = 'normal', children } = props
  const helpId = useId()
  return (
    <fieldset
      className="ws-field"
      data-invalid={Boolean(error)}
      data-size={size}
      aria-describedby={help ? helpId : undefined}
    >
      <legend className="ws-field-label">
        {label}
        {required && <Required label={requiredLabel} />}
      </legend>
      {help && (
        <p className="ws-field-help" id={helpId}>
          {help}
        </p>
      )}
      {children}
      {error && (
        <p className="ws-field-error" role="alert">
          <Icon name="warning" />
          {error}
        </p>
      )}
    </fieldset>
  )
}
