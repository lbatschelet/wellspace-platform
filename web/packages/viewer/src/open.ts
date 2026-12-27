import { fetchPlace } from './fetchPlace'
import { createPlanViewer } from './plan'
import type { CreateViewer, Floor, Marker, Place, PlaceViewer, Position, View, ViewerEvents } from './types'

/** How much of the wait is over once the code of the 3D view is here: it is about a third of the first files. */
const CODE_PART = 0.3

function draws3d(): boolean {
  return document.createElement('canvas').getContext('webgl2') !== null
}

async function choose(place: Place): Promise<CreateViewer> {
  if (place.tileset === null || !draws3d()) return createPlanViewer
  return (await import('./scene')).createSceneViewer
}

/**
 * Picks the view that fits the place and the device, and fetches the large 3D part only then.
 * What the app asks for before that is remembered and shown as soon as there is a view.
 */
class ChoosingViewer implements PlaceViewer {
  private viewer: PlaceViewer | null = null
  private markers: readonly Marker[] = []
  private draft: Position | null = null
  private placing = false
  private floor: Floor | null = null
  private gone = false
  private wanted: View | undefined

  constructor(
    private readonly element: HTMLElement,
    private readonly events: ViewerEvents,
  ) {}

  async load(url: string): Promise<Place> {
    const place = await fetchPlace(url)
    const create = await choose(place)
    if (this.gone) return place
    this.viewer?.dispose()
    const { onProgress } = this.events
    onProgress?.(CODE_PART)
    this.viewer = create(this.element, {
      ...this.events,
      onProgress: (part) => onProgress?.(CODE_PART + (1 - CODE_PART) * part),
    })
    this.viewer.setPlacing(this.placing)
    const loaded = await this.viewer.load(url)
    this.viewer.setMarkers(this.markers)
    this.viewer.setDraft(this.draft)
    this.viewer.setFloor(this.floor)
    if (this.wanted) this.viewer.show(this.wanted)
    this.wanted = undefined
    return loaded
  }

  setMarkers(markers: readonly Marker[]): void {
    this.markers = markers
    this.viewer?.setMarkers(markers)
  }

  setDraft(position: Position | null): void {
    this.draft = position
    this.viewer?.setDraft(position)
  }

  setPlacing(on: boolean): void {
    this.placing = on
    this.viewer?.setPlacing(on)
  }

  setFloor(floor: Floor | null): void {
    this.floor = floor
    this.viewer?.setFloor(floor)
  }

  show(view?: View): void {
    if (this.viewer) this.viewer.show(view)
    else this.wanted = view
  }

  focus(position: Position, coveredBelow: boolean): void {
    this.viewer?.focus(position, coveredBelow)
  }

  view(): View {
    if (!this.viewer) throw new Error('Nothing is shown yet')
    return this.viewer.view()
  }

  dispose(): void {
    this.gone = true
    this.viewer?.dispose()
  }
}

export const createViewer: CreateViewer = (element, events) => new ChoosingViewer(element, events)
