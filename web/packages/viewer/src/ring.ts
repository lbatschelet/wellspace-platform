import type { Position } from './types'

type Point = readonly [number, number]

/** Whether the position lies inside the ring. The server uses the same rule, see common/geometry.py. */
export function contains(ring: readonly Point[], { e, n }: Pick<Position, 'e' | 'n'>): boolean {
  let inside = false
  let [e1, n1] = ring.at(-1) ?? [0, 0]
  for (const [e2, n2] of ring) {
    if (n1 > n !== n2 > n && e < ((e2 - e1) * (n - n1)) / (n2 - n1) + e1) inside = !inside
    ;[e1, n1] = [e2, n2]
  }
  return inside
}
