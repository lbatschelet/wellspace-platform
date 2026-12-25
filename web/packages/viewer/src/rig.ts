import { MathUtils, PerspectiveCamera, Plane, Raycaster, Vector2, Vector3 } from 'three'

/** A point on the screen in pixels from the top left of the view. */
export interface Pixel {
  x: number
  y: number
}

/** How far the camera leans back from looking straight down. Fixed, so that nobody gets lost. */
const TILT = MathUtils.degToRad(50)
const UP = new Vector3(0, 0, 1)
const NEAREST_M = 6
const FARTHEST = 2.5

/** The camera, described by the spot on the ground it looks at. Everything in scene metres: z is up. */
export class Rig {
  readonly camera = new PerspectiveCamera(45, 1, 1, 10_000)
  readonly target = new Vector3()
  distance = 100
  /** Radians clockwise from north. */
  bearing = 0
  size: Pixel = { x: 1, y: 1 }
  private readonly raycaster = new Raycaster()
  private low = new Vector2(-Infinity, -Infinity)
  private high = new Vector2(Infinity, Infinity)

  constructor() {
    this.camera.up.copy(UP)
  }

  /** The target stays inside this rectangle, so that the place cannot be lost. */
  limit(low: Vector2, high: Vector2): void {
    this.low = low
    this.high = high
    this.update()
  }

  resize(size: Pixel): void {
    this.size = { x: Math.max(size.x, 1), y: Math.max(size.y, 1) }
    this.camera.aspect = this.size.x / this.size.y
    this.update()
  }

  look(target: Vector3, distance: number, bearing: number): void {
    this.target.copy(target)
    this.distance = distance
    this.bearing = bearing
    this.update()
  }

  /** Moves the ground so that what was under `from` is now under `to`. */
  drag(from: Pixel, to: Pixel): void {
    const [a, b] = [this.groundAt(from), this.groundAt(to)]
    if (!a || !b) return
    this.target.add(a.sub(b))
    this.update()
  }

  /** A factor below 1 comes closer. The ground under `at` stays where it is. */
  zoom(factor: number, at: Pixel): void {
    this.around(at, () => {
      this.distance *= factor
    })
  }

  turn(angle: number, at: Pixel): void {
    this.around(at, () => {
      this.bearing += angle
    })
  }

  ray(at: Pixel): Raycaster {
    const point = new Vector2((at.x / this.size.x) * 2 - 1, 1 - (at.y / this.size.y) * 2)
    this.raycaster.setFromCamera(point, this.camera)
    return this.raycaster
  }

  /** Where this point of the scene appears on the screen, or null if it is behind the camera. */
  project(point: Vector3): Pixel | null {
    const p = point.clone().project(this.camera)
    if (p.z > 1) return null
    return { x: ((p.x + 1) / 2) * this.size.x, y: ((1 - p.y) / 2) * this.size.y }
  }

  /** How many metres one pixel covers around the target. */
  metresPerPixel(): number {
    return (2 * this.distance * Math.tan(MathUtils.degToRad(this.camera.fov) / 2)) / this.size.y
  }

  private around(at: Pixel, change: () => void): void {
    const before = this.groundAt(at)
    change()
    this.update()
    const after = this.groundAt(at)
    if (before && after) this.target.add(before.sub(after))
    this.update()
  }

  private groundAt(at: Pixel): Vector3 | null {
    const level = new Plane(UP, -this.target.z)
    return this.ray(at).ray.intersectPlane(level, new Vector3())
  }

  private update(): void {
    const { target, camera } = this
    const span = this.high.distanceTo(this.low)
    this.distance = MathUtils.clamp(this.distance, NEAREST_M, Math.max(span * FARTHEST, NEAREST_M))
    target.x = MathUtils.clamp(target.x, this.low.x, this.high.x)
    target.y = MathUtils.clamp(target.y, this.low.y, this.high.y)
    const back = Math.sin(TILT) * this.distance
    camera.position.set(
      target.x - Math.sin(this.bearing) * back,
      target.y - Math.cos(this.bearing) * back,
      target.z + Math.cos(TILT) * this.distance,
    )
    camera.near = this.distance / 50
    camera.far = this.distance * 20 + 1000
    camera.lookAt(target)
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
  }
}
