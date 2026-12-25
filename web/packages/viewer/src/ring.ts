import type { Position } from './types'

type Point = readonly [number, number]

/** Whether the position lies inside the ring. The server uses the same rule, see common/geometry.py. */
export function contains(ring: readonly Point[], { e, n }: Pick<Position, 'e' | 'n'>): boolean {
  let inside = false
  ring.forEach(([e1, n1], i) => {
    const [e2, n2] = ring[(i + 1) % ring.length] ?? [e1, n1]
    if (n1 > n !== n2 > n && e < ((e2 - e1) * (n - n1)) / (n2 - n1) + e1) inside = !inside
  })
  return inside
}
