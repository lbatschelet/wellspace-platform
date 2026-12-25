import type { ButtonHTMLAttributes } from 'react'

import { Icon, type IconName } from './Icon'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  kind?: 'primary' | 'normal' | 'quiet' | 'danger'
  /** Large for the one thing to do on a screen. */
  size?: 'small' | 'normal' | 'large'
  icon?: IconName | undefined
  /** At the end only for an arrow that leads on. */
  iconAt?: 'start' | 'end'
}

export function Button({
  kind = 'normal',
  size = 'normal',
  type = 'button',
  icon,
  iconAt = 'start',
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      type={type}
      className="ws-button"
      data-kind={kind}
      data-size={size}
      data-icon-at={iconAt}
    >
      {icon && <Icon name={icon} />}
      {children}
    </button>
  )
}

export interface IconButtonProps extends Omit<ButtonProps, 'children' | 'iconAt'> {
  icon: IconName
  /** What the button does, for people who cannot see the icon. */
  label: string
}

export function IconButton({ icon, label, kind = 'normal', size = 'normal', ...rest }: IconButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      className="ws-button"
      data-kind={kind}
      data-size={size}
      data-icon-only
      aria-label={label}
      title={label}
    >
      <Icon name={icon} />
    </button>
  )
}
