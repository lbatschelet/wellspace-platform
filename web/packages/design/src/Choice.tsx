import type { ReactNode } from 'react'

export interface ChoiceProps {
  /** One of several, or any number of them. */
  kind: 'one' | 'many'
  /** Choices with the same name belong together. */
  name: string
  checked: boolean
  onChange: (checked: boolean) => void
  children: ReactNode
}

export function Choice({ kind, name, checked, onChange, children }: ChoiceProps) {
  return (
    <label className="ws-choice">
      <input
        type={kind === 'one' ? 'radio' : 'checkbox'}
        name={name}
        checked={checked}
        onChange={(event) => {
          onChange(event.target.checked)
        }}
      />
      <span>{children}</span>
    </label>
  )
}
