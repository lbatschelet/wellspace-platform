import type { ReactNode } from 'react'

import { IconButton } from './Button'
import { Icon } from './Icon'

export interface PointedSpotProps {
  name: string
  removeLabel: string
  onRemove: () => void
  /** What is said about it. */
  children?: ReactNode
}

/** A spot that somebody pointed at in the 3D place. */
export function PointedSpot({ name, removeLabel, onRemove, children }: PointedSpotProps) {
  return (
    <div className="ws-spot" role="group" aria-label={name}>
      <div className="ws-spot-head">
        <Icon name="pin" />
        <strong>{name}</strong>
        <IconButton icon="trash" kind="quiet" size="small" label={removeLabel} onClick={onRemove} />
      </div>
      {children}
    </div>
  )
}
