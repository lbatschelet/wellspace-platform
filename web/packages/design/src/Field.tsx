import type { ReactNode } from 'react'

export interface FieldProps {
  label: string
  help?: string | undefined
  error?: string | undefined
  required?: boolean
  children: ReactNode
}

/** A question or setting: its name, a hint, the control, and what is wrong with it. */
export function Field({ label, help, error, required = false, children }: FieldProps) {
  return (
    <fieldset className="ws-field" data-invalid={Boolean(error)}>
      <legend className="ws-field-label">
        {label}
        {required && <span aria-hidden> *</span>}
      </legend>
      {help && <p className="ws-field-help">{help}</p>}
      {children}
      {error && (
        <p className="ws-field-error" role="alert">
          {error}
        </p>
      )}
    </fieldset>
  )
}
