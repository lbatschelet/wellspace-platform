import type { Box3, Object3D, WebGLRenderer } from 'three'

import { Shade } from './shade'
import { sunAt } from './sun'
import type { Position } from './types'

/** Degrees. Below, hills and far houses may hide the sun, and we do not know those. As in the download. */
const LOW = 10
const EVERY_MS = 5 * 60_000

/** Keeps the shadows where they are at this moment, as if the sky was clear. */
export class Daylight {
  private readonly shade: Shade
  private readonly clock: number
  private indoors = false

  constructor(
    renderer: WebGLRenderer,
    place: Box3,
    private readonly spot: Position,
    private readonly onChange: () => void,
  ) {
    this.shade = new Shade(renderer, place)
    this.clock = window.setInterval(this.update, EVERY_MS)
  }

  get uniforms(): Shade['uniforms'] {
    return this.shade.uniforms
  }

  cast(piece: Object3D): void {
    this.shade.cast(piece)
    this.update()
  }

  /** While one storey is shown, the roof is cut off. Its shadow would lie over everything. */
  setIndoors(on: boolean): void {
    this.indoors = on
    this.update()
  }

  dispose(): void {
    window.clearInterval(this.clock)
    this.shade.dispose()
  }

  private readonly update = (): void => {
    const sun = sunAt(this.spot, new Date())
    this.shade.shine(this.indoors || sun.height < LOW ? null : sun)
    this.onChange()
  }
}
