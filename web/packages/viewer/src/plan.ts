import './viewer.css'

import { credits } from './credits'
import { fetchPlace } from './fetchPlace'
import { contains } from './ring'
import type { CreateViewer, Marker, Place, Position, View, ViewerEvents } from './types'

const SVG = 'http://www.w3.org/2000/svg'
const DRAG_THRESHOLD_PX = 6
const CLOSE_M = 120

/** Straight down, a view covers about as many metres as the camera is away. */
interface Window {
  e: number
  n: number
  width: number
}

interface Drag {
  x: number
  y: number
  from: Window
  moved: boolean
  /** What the finger went down on. When it lifts, the browser names the whole plan instead. */
  marker: string | null
}

function shape(name: string, attributes: Record<string, string | number>): SVGElement {
  const element = document.createElementNS(SVG, name)
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value))
  return element
}

/**
 * A flat plan of the place: the boundary and the markers, without the 3D model. For places without a model,
 * for devices that cannot draw 3D, and for tests.
 */
class PlanViewer {
  private readonly svg = shape('svg', { class: 'plan', width: '100%', height: '100%' })
  private place: Place | null = null
  private height = 0
  private window: Window = { e: 0, n: 0, width: 100 }
  private markers: readonly Marker[] = []
  private draft: Position | null = null
  private placing = false
  private drag: Drag | null = null

  constructor(
    private readonly element: HTMLElement,
    private readonly events: ViewerEvents,
  ) {
    this.svg.style.touchAction = 'none'
    this.svg.addEventListener('pointerdown', this.onDown)
    this.svg.addEventListener('pointermove', this.onMove)
    this.svg.addEventListener('pointerup', this.onUp)
    this.svg.addEventListener('pointercancel', this.onCancel)
    this.svg.addEventListener('dblclick', this.onDouble)
    this.svg.addEventListener('wheel', this.onWheel, { passive: false })
    element.replaceChildren(this.svg)
  }

  async load(url: string): Promise<Place> {
    this.place = await fetchPlace(url)
    this.height = this.place.origin.h
    this.element.querySelector('.viewer-credits')?.remove()
    this.element.append(credits(this.place.credits))
    this.show()
    return this.place
  }

  setMarkers(markers: readonly Marker[]): void {
    this.markers = markers
    this.draw()
  }

  setDraft(position: Position | null): void {
    this.draft = position
    this.draw()
  }

  setPlacing(on: boolean): void {
    this.placing = on
    this.svg.style.cursor = on ? 'crosshair' : 'grab'
  }

  setFloor(): void {
    // A plan has no floors to hide.
  }

  show(view = this.place?.start_view): void {
    if (view) this.window = { e: view.target.e, n: view.target.n, width: view.distance }
    this.draw()
  }

  focus({ e, n }: Position, coveredBelow: boolean): void {
    this.window = { ...this.window, width: Math.min(this.window.width, CLOSE_M) }
    const { width, height, metres } = this.size()
    const lower = coveredBelow && height > width ? (height / 3) * metres : 0
    this.window = { ...this.window, e, n: n - lower }
    this.draw()
  }

  view(): View {
    const { e, n, width } = this.window
    return { target: { e, n, h: this.height }, distance: width, bearing: 0 }
  }

  dispose(): void {
    this.element.replaceChildren()
  }

  private size(): { width: number; height: number; metres: number } {
    const box = this.svg.getBoundingClientRect()
    const [width, height] = [box.width || 1, box.height || 1]
    return { width, height, metres: this.window.width / Math.min(width, height) }
  }

  private positionAt(event: MouseEvent): Position {
    const box = this.svg.getBoundingClientRect()
    const { width, height, metres } = this.size()
    return {
      e: this.window.e + (event.clientX - box.left - width / 2) * metres,
      n: this.window.n - (event.clientY - box.top - height / 2) * metres,
      h: this.height,
    }
  }

  private choose(event: MouseEvent): void {
    if (!this.place) return
    const position = this.positionAt(event)
    if (contains(this.place.boundary, position)) this.events.onPlace?.(position)
    else this.events.onOutside?.()
  }

  private readonly onDown = (event: PointerEvent): void => {
    // So that letting go outside the plan is noticed too.
    this.svg.setPointerCapture(event.pointerId)
    const marker = (event.target as Element).getAttribute('data-marker')
    this.drag = { x: event.clientX, y: event.clientY, from: this.window, moved: false, marker }
  }

  private readonly onMove = (event: PointerEvent): void => {
    if (!this.drag) return
    const { x, y, from } = this.drag
    const [dx, dy] = [event.clientX - x, event.clientY - y]
    this.drag.moved ||= Math.hypot(dx, dy) > DRAG_THRESHOLD_PX
    if (!this.drag.moved) return
    const { metres } = this.size()
    this.window = { ...from, e: from.e - dx * metres, n: from.n + dy * metres }
    this.draw()
  }

  private readonly onCancel = (): void => {
    this.drag = null
  }

  private readonly onUp = (event: PointerEvent): void => {
    const { drag } = this
    this.drag = null
    if (!drag || drag.moved) return
    if (this.placing) this.choose(event)
    else if (drag.marker) this.events.onMarker?.(drag.marker)
  }

  private readonly onDouble = (event: MouseEvent): void => {
    if (!this.placing) this.choose(event)
  }

  private readonly onWheel = (event: WheelEvent): void => {
    event.preventDefault()
    const width = this.window.width * Math.exp(event.deltaY * 0.001)
    this.window = { ...this.window, width: Math.min(5000, Math.max(5, width)) }
    this.draw()
  }

  private draw(): void {
    if (!this.place) return
    const { width, height, metres } = this.size()
    const { e, n } = this.window
    const at = (p: { e: number; n: number }): [number, number] => [
      width / 2 + (p.e - e) / metres,
      height / 2 - (p.n - n) / metres,
    ]
    const outline = this.place.boundary.map(([be, bn]) => at({ e: be, n: bn }).join(',')).join(' ')
    const dots = this.markers.map((marker) => {
      const [cx, cy] = at(marker.position)
      return shape('circle', {
        cx,
        cy,
        r: 9,
        fill: marker.color,
        stroke: 'white',
        'stroke-width': 2,
        opacity: marker.waiting ? 0.6 : 1,
        'data-marker': marker.id,
        role: 'button',
        'aria-label': marker.label,
      })
    })
    const area = shape('polygon', { points: outline, class: 'plan-area' })
    this.svg.replaceChildren(area, ...dots)
    if (!this.draft) return
    const [cx, cy] = at(this.draft)
    this.svg.append(shape('circle', { cx, cy, r: 12, class: 'plan-draft', fill: 'none', 'stroke-width': 4 }))
  }
}

export const createPlanViewer: CreateViewer = (element, events) => new PlanViewer(element, events)
