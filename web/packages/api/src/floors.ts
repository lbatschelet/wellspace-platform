import type { Floor } from './types'

/** The ground is a little uneven. */
const TOLERANCE_M = 0.5

/** The floor on which something stands. */
export function floorAt(floors: readonly Floor[], spot: { h: number } | null | undefined): Floor | undefined {
  if (!spot) return undefined
  return floors.find(({ lowest, highest }) => lowest - TOLERANCE_M <= spot.h && spot.h < highest)
}

/** The top one first, as in a lift. */
export function fromTheTop(floors: readonly Floor[]): Floor[] {
  return floors.toSorted((one, other) => other.lowest - one.lowest)
}
