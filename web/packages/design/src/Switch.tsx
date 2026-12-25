export interface SwitchProps {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  disabled?: boolean
}

/** Turns a setting on or off at once. For an answer in a survey, use Choice. */
export function Switch({ label, checked, onChange, disabled = false }: SwitchProps) {
  return (
    <label className="ws-switch">
      <span>{label}</span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        disabled={disabled}
        onChange={(event) => {
          onChange(event.target.checked)
        }}
      />
    </label>
  )
}
