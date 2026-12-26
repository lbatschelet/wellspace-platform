import { MathUtils, Vector3 } from 'three'

import type { Rig } from './rig'

const GLIDE_MS = 600
const CLOSE_M = 120
/** So many camera distances further back, a spot appears about a sixth below the upper edge. */
const BACK = 0.63

/** Moves the camera gently, so that people see where they are taken. At once for those who want no motion. */
export class Glide {
  private waiting = 0

  constructor(
    private readonly rig: Rig,
    private readonly draw: () => void,
  ) {}

  /** With `coveredBelow` the spot ends up near the upper edge of a tall screen instead of in its middle. */
  closeTo(spot: Vector3, coveredBelow: boolean): void {
    const { bearing, size } = this.rig
    const distance = Math.min(this.rig.distance, CLOSE_M)
    const back = coveredBelow && size.y > size.x ? BACK * distance : 0
    const ahead = new Vector3(Math.sin(bearing), Math.cos(bearing), 0)
    this.to(spot.clone().addScaledVector(ahead, -back), distance)
  }

  stop(): void {
    cancelAnimationFrame(this.waiting)
  }

  private to(target: Vector3, distance: number): void {
    this.stop()
    const { bearing } = this.rig
    const from = { target: this.rig.target.clone(), distance: this.rig.distance }
    const start = performance.now()
    const length = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : GLIDE_MS
    const step = (): void => {
      const part = length === 0 ? 1 : Math.min((performance.now() - start) / length, 1)
      const eased = MathUtils.smoothstep(part, 0, 1)
      const near = from.distance * (distance / from.distance) ** eased
      this.rig.look(from.target.clone().lerp(target, eased), near, bearing)
      this.draw()
      if (part < 1) this.waiting = requestAnimationFrame(step)
    }
    step()
  }
}
