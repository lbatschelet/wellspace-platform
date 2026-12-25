import type { ButtonHTMLAttributes } from 'react'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  kind?: 'primary' | 'normal' | 'quiet' | 'danger'
}

export function Button({ kind = 'normal', type = 'button', ...rest }: ButtonProps) {
  return <button {...rest} type={type} className="ws-button" data-kind={kind} />
}
