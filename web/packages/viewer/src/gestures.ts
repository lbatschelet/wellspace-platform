import type { Pixel, Rig } from './rig'

const DRAG_THRESHOLD_PX = 6
const DOUBLE_TAP_MS = 320
const DOUBLE_TAP_PX = 30
const WHEEL_SPEED = 0.0012
const TURN_PER_PIXEL = 0.006
const KEY_STEP_PX = 60
const KEY_ZOOM = 1.25
const KEY_TURN = Math.PI / 12

export interface GestureEvents {
  onChange: () => void
  onTap: (at: Pixel, taps: 1 | 2) => void
}

/**
 * One finger moves the map, two fingers zoom and turn it. With a mouse: drag to move, wheel to zoom,
 * right button to turn. With a keyboard: arrows, plus and minus, and brackets to turn.
 */
export class Gestures {
  private readonly fingers = new Map<number, Pixel>()
  private start: Pixel | null = null
  private turning = false
  private lastTap = { at: { x: 0, y: 0 }, time: -Infinity }

  constructor(
    private readonly element: HTMLElement,
    private readonly rig: Rig,
    private readonly events: GestureEvents,
  ) {
    element.style.touchAction = 'none'
    element.addEventListener('pointerdown', this.onDown)
    element.addEventListener('pointermove', this.onMove)
    element.addEventListener('pointerup', this.onUp)
    element.addEventListener('pointercancel', this.onCancel)
    element.addEventListener('wheel', this.onWheel, { passive: false })
    element.addEventListener('keydown', this.onKey)
    element.addEventListener('contextmenu', this.onMenu)
  }

  dispose(): void {
    this.element.removeEventListener('pointerdown', this.onDown)
    this.element.removeEventListener('pointermove', this.onMove)
    this.element.removeEventListener('pointerup', this.onUp)
    this.element.removeEventListener('pointercancel', this.onCancel)
    this.element.removeEventListener('wheel', this.onWheel)
    this.element.removeEventListener('keydown', this.onKey)
    this.element.removeEventListener('contextmenu', this.onMenu)
  }

  private at(event: MouseEvent): Pixel {
    const box = this.element.getBoundingClientRect()
    return { x: event.clientX - box.left, y: event.clientY - box.top }
  }

  private readonly onDown = (event: PointerEvent): void => {
    this.element.setPointerCapture(event.pointerId)
    this.fingers.set(event.pointerId, this.at(event))
    this.turning = event.button === 2
    // A second finger means this is no tap, however little either of them moves.
    this.start = this.fingers.size === 1 && !this.turning ? this.at(event) : null
  }

  private readonly onMove = (event: PointerEvent): void => {
    const before = this.fingers.get(event.pointerId)
    if (!before) return
    const now = this.at(event)
    if (this.start && distance(this.start, now) <= DRAG_THRESHOLD_PX) return
    this.start = null
    this.fingers.set(event.pointerId, now)
    const other = [...this.fingers].find(([id]) => id !== event.pointerId)?.[1]
    if (other) this.pinch(other, before, now)
    else if (this.turning) this.rig.turn((now.x - before.x) * TURN_PER_PIXEL, this.middle())
    else this.rig.drag(before, now)
    this.events.onChange()
  }

  private pinch(other: Pixel, before: Pixel, now: Pixel): void {
    const centre = { x: (other.x + now.x) / 2, y: (other.y + now.y) / 2 }
    this.rig.drag({ x: (other.x + before.x) / 2, y: (other.y + before.y) / 2 }, centre)
    this.rig.zoom(distance(other, before) / Math.max(distance(other, now), 1), centre)
    const turn = angle(other, before) - angle(other, now)
    this.rig.turn(Math.atan2(Math.sin(turn), Math.cos(turn)), centre)
  }

  private readonly onUp = (event: PointerEvent): void => {
    const tapped = this.start
    this.onCancel(event)
    if (!tapped) return
    const again =
      event.timeStamp - this.lastTap.time < DOUBLE_TAP_MS && distance(this.lastTap.at, tapped) < DOUBLE_TAP_PX
    this.lastTap = { at: tapped, time: again ? -Infinity : event.timeStamp }
    this.events.onTap(tapped, again ? 2 : 1)
  }

  private readonly onCancel = (event: PointerEvent): void => {
    this.fingers.delete(event.pointerId)
    this.start = null
  }

  private readonly onWheel = (event: WheelEvent): void => {
    event.preventDefault()
    this.rig.zoom(Math.exp(event.deltaY * WHEEL_SPEED), this.at(event))
    this.events.onChange()
  }

  private readonly onKey = (event: KeyboardEvent): void => {
    const action = this.keys[event.key]
    if (!action || event.target !== this.element) return
    event.preventDefault()
    action()
    this.events.onChange()
  }

  private readonly onMenu = (event: Event): void => {
    event.preventDefault()
  }

  private middle(): Pixel {
    return { x: this.rig.size.x / 2, y: this.rig.size.y / 2 }
  }

  private step(x: number, y: number): void {
    const middle = this.middle()
    this.rig.drag(middle, { x: middle.x + x, y: middle.y + y })
  }

  private readonly keys: Partial<Record<string, () => void>> = {
    ArrowLeft: () => {
      this.step(KEY_STEP_PX, 0)
    },
    ArrowRight: () => {
      this.step(-KEY_STEP_PX, 0)
    },
    ArrowUp: () => {
      this.step(0, KEY_STEP_PX)
    },
    ArrowDown: () => {
      this.step(0, -KEY_STEP_PX)
    },
    '+': () => {
      this.rig.zoom(1 / KEY_ZOOM, this.middle())
    },
    '-': () => {
      this.rig.zoom(KEY_ZOOM, this.middle())
    },
    '[': () => {
      this.rig.turn(-KEY_TURN, this.middle())
    },
    ']': () => {
      this.rig.turn(KEY_TURN, this.middle())
    },
  }
}

function distance(a: Pixel, b: Pixel): number {
  return Math.hypot(a.x - b.x, a.y - b.y)
}

function angle(from: Pixel, to: Pixel): number {
  return Math.atan2(to.y - from.y, to.x - from.x)
}
