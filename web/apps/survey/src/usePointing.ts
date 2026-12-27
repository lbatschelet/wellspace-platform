import type { Position } from '@wellspace/viewer'
import { useState } from 'react'

/** Somebody points at a spot in the place, for a question that asks where something is. */
export interface Pointing {
  /** What was asked. */
  title: string
  /** The spots given so far. */
  others: readonly Position[]
  /** Can still be moved. Null until the first tap. */
  at: Position | null
  /** Back to the question, with this spot or none. */
  end: (spot: Position | null) => void
}

export function usePointing() {
  const [now, setNow] = useState<Pointing | null>(null)
  return {
    now,
    pointAt: (title: string, others: readonly Position[]) =>
      new Promise<Position | null>((resolve) => {
        const end = (spot: Position | null) => {
          setNow(null)
          resolve(spot)
        }
        setNow({ title, others, at: null, end })
      }),
    /** Null takes the spot away again. */
    move: (at: Position | null) => {
      setNow((pointing) => pointing && { ...pointing, at })
    },
  }
}
