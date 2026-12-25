import type { ReactNode } from 'react'

import { Icon, type IconName } from './Icon'

const ICONS = { info: 'info', success: 'success', warning: 'warning', error: 'error' } as const

export interface NoticeProps {
  kind?: keyof typeof ICONS
  /** Instead of the usual one, when a picture explains the message better. */
  icon?: IconName
  children: ReactNode
}

export function Notice({ kind = 'info', icon, children }: NoticeProps) {
  return (
    <div className="ws-notice" data-kind={kind} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon name={icon ?? ICONS[kind]} />
      <div>{children}</div>
    </div>
  )
}
