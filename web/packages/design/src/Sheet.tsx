import type { CSSProperties, ReactNode } from 'react'

import { type Scheme, schemeStyle } from './scheme'

export interface SheetProps {
  label: string
  scheme: Scheme
  children: ReactNode
}

/** The question sheet of a project outside of a dialog, for previews. */
export function Sheet({ label, scheme, children }: SheetProps) {
  return (
    <section className="ws-sheet" data-scheme aria-label={label} style={schemeStyle(scheme) as CSSProperties}>
      {children}
    </section>
  )
}
