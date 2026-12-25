import type { ReactNode } from 'react'

export interface NoticeProps {
  kind?: 'info' | 'success' | 'error'
  children: ReactNode
}

export function Notice({ kind = 'info', children }: NoticeProps) {
  return (
    <div className="ws-notice" data-kind={kind} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
    </div>
  )
}
