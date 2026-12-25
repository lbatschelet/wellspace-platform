import { Field, TextInput } from '@wellspace/design'

export interface NumberFieldProps {
  label: string
  value: number
  onChange: (value: number) => void
  min?: number
  step?: number | 'any'
}

export function NumberField({ label, value, onChange, min, step = 'any' }: NumberFieldProps) {
  return (
    <Field label={label}>
      <TextInput
        type="number"
        aria-label={label}
        {...{ min, step, value }}
        onChange={({ target }) => {
          if (Number.isFinite(target.valueAsNumber)) onChange(target.valueAsNumber)
        }}
      />
    </Field>
  )
}
