import { Color, Vector3 } from 'three'

import type { Rig } from './rig'
import type { Marker } from './types'

/** Markers closer together than about this merge into one. */
const MERGE_PX = 44

export interface Cluster {
  markers: Marker[]
  at: Vector3
}

type ToScene = (marker: Marker) => Vector3

/**
 * Merges markers that would cover each other. The squares they are sorted into are fixed to the ground and
 * change size only in steps, so nothing jumps while the map moves.
 */
export function cluster(markers: readonly Marker[], toScene: ToScene, metresPerPixel: number): Cluster[] {
  const side = 2 ** Math.round(Math.log2(MERGE_PX * metresPerPixel))
  const squares = new Map<string, Cluster>()
  for (const marker of markers) {
    const at = toScene(marker)
    const key = `${Math.floor(at.x / side)}/${Math.floor(at.y / side)}/${Math.floor(at.z / side)}`
    const square = squares.get(key)
    if (square) {
      square.at.add(at)
      square.markers.push(marker)
    } else squares.set(key, { markers: [marker], at })
  }
  for (const square of squares.values()) square.at.divideScalar(square.markers.length)
  return [...squares.values()]
}

export function averageColor(colors: readonly string[]): string {
  const sum = new Color(0, 0, 0)
  for (const color of colors) sum.add(new Color(color))
  return `#${sum.multiplyScalar(1 / Math.max(colors.length, 1)).getHexString()}`
}

/** Pins as ordinary buttons above the 3D view, so that a keyboard and a screen reader reach them. */
export class Pins {
  readonly layer = document.createElement('div')
  private readonly draft = document.createElement('div')
  private markers: readonly Marker[] = []
  private draftAt: Vector3 | null = null
  private shown: { button: HTMLButtonElement; at: Vector3 }[] = []
  private scale = NaN

  constructor(
    private readonly rig: Rig,
    private readonly toScene: ToScene,
    private readonly choose: (cluster: Cluster) => void,
  ) {
    this.layer.className = 'viewer-pins'
    this.draft.className = 'viewer-draft'
    this.draft.hidden = true
    this.layer.append(this.draft)
  }

  setMarkers(markers: readonly Marker[]): void {
    this.markers = markers
    this.scale = NaN
  }

  setDraft(at: Vector3 | null): void {
    this.draftAt = at
  }

  /** Called with every picture that is drawn. */
  update(): void {
    const scale = Math.round(Math.log2(MERGE_PX * this.rig.metresPerPixel()))
    if (this.scale !== scale) this.rebuild(scale)
    for (const { button, at } of this.shown) this.move(button, at)
    this.draft.hidden = !this.draftAt
    if (this.draftAt) this.move(this.draft, this.draftAt)
  }

  private rebuild(scale: number): void {
    this.scale = scale
    for (const { button } of this.shown) button.remove()
    const clusters = cluster(this.markers, this.toScene, this.rig.metresPerPixel())
    this.shown = clusters.map((group) => ({ button: this.button(group), at: group.at }))
    this.layer.prepend(...this.shown.map(({ button }) => button))
  }

  private button(group: Cluster): HTMLButtonElement {
    const { markers } = group
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'viewer-pin'
    button.style.setProperty('--pin', averageColor(markers.map(({ color }) => color)))
    button.classList.toggle(
      'viewer-pin-waiting',
      markers.every(({ waiting }) => waiting),
    )
    const [first] = markers
    if (markers.length > 1) button.textContent = String(markers.length)
    button.setAttribute(
      'aria-label',
      markers.length > 1 ? `${markers.length} × ${first?.label ?? ''}` : (first?.label ?? ''),
    )
    button.addEventListener('click', () => {
      this.choose(group)
    })
    return button
  }

  private move(element: HTMLElement, at: Vector3): void {
    const pixel = this.rig.project(at)
    element.style.visibility = pixel ? '' : 'hidden'
    if (pixel) element.style.transform = `translate(${pixel.x.toFixed(1)}px, ${pixel.y.toFixed(1)}px)`
  }
}
