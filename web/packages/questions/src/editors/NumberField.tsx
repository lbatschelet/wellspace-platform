import { Field, TextInput } from '@wellspace/design'
import { useState } from 'react'

export interface NumberFieldProps {
  label: string
  value: number
  onChange: (value: number) => void
  min?: number
  step?: number | 'any'
}

/** While typing, the field may be empty or half a number. Only whole numbers go on, and leaving shows the last. */
export function NumberField({ label, value, onChange, min, step = 'any' }: NumberFieldProps) {
  const [typed, setTyped] = useState<string | null>(null)
  return (
    <Field label={label}>
      <TextInput
        type="number"
        aria-label={label}
        {...{ min, step }}
        value={typed ?? value}
        onBlur={() => {
          setTyped(null)
        }}
        onChange={({ target }) => {
          setTyped(target.value)
          if (Number.isFinite(target.valueAsNumber)) onChange(target.valueAsNumber)
        }}
      />
    </Field>
  )
}
