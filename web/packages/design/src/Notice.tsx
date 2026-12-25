import type { ReactNode } from 'react'

import { Icon } from './Icon'

const ICONS = { info: 'info', success: 'check', warning: 'warning', error: 'warning' } as const

export interface NoticeProps {
  kind?: keyof typeof ICONS
  children: ReactNode
}

export function Notice({ kind = 'info', children }: NoticeProps) {
  return (
    <div className="ws-notice" data-kind={kind} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon name={ICONS[kind]} />
      <div>{children}</div>
    </div>
  )
}
