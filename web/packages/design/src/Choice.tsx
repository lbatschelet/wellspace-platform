import type { ReactNode } from 'react'

import { Slider, type SliderProps } from './Slider'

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
    <label className="ws-choice" data-checked={checked}>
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

export interface ChoiceListProps {
  children: ReactNode
  /** The choices are steps of a scale: they stay below each other, however much room there is. */
  inOrder?: boolean
}

/** Sets choices below each other, and side by side where there is room. */
export function ChoiceList({ children, inOrder = false }: ChoiceListProps) {
  return (
    <div className="ws-choices" data-in-order={inOrder}>
      {children}
    </div>
  )
}

export interface RatedChoiceProps extends Omit<SliderProps, 'label'> {
  name: string
  label: string
  checked: boolean
  onCheck: (checked: boolean) => void
}

/** Something to tick and then rate. The slider appears once it is ticked. */
export function RatedChoice({ name, label, checked, onCheck, ...slider }: RatedChoiceProps) {
  return (
    <div className="ws-rated" data-checked={checked}>
      <Choice kind="many" name={name} checked={checked} onChange={onCheck}>
        {label}
      </Choice>
      {checked && <Slider label={label} {...slider} resting />}
    </div>
  )
}
