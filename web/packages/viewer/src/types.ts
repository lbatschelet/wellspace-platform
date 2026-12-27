/**
 * The border between the apps and any 3D view. Positions are Swiss coordinates (LV95, LN02) in metres.
 * Changing this file is a change of contract.
 */

export interface Position {
  e: number
  n: number
  h: number
}

export interface View {
  target: Position
  distance: number
  bearing: number
}

export interface Credit {
  text: string
  url?: string
  data_date?: string
}

/** A storey of a building, in LN02: where people stand, and where the place is cut open to look at it. */
export interface Floor {
  lowest: number
  highest: number
}

/** `place.json`, see contracts/place.schema.json. */
export interface Place {
  format: 1
  origin: Position
  boundary: [number, number][]
  extent: { min: Position; max: Position }
  tileset: string | null
  credits: Credit[]
  start_view: View
  size: { first_view_bytes: number; total_bytes: number }
}

export interface Marker {
  id: string
  position: Position
  /** Any CSS colour. Markers that merge show the average of theirs. */
  color: string
  /** Read out by screen readers. */
  label: string
  /** Not approved yet: shown lighter. */
  waiting?: boolean
}

export interface ViewerEvents {
  /** The person chose a spot inside the boundary: a tap while placing, or a double-click at any time. */
  onPlace?: (position: Position) => void
  /** The person chose a spot outside the boundary, or empty space. Nothing was placed. */
  onOutside?: () => void
  onMarker?: (id: string) => void
  /** How much of what `load` waits for has arrived, from 0 to 1. Never falls during one load. */
  onProgress?: (part: number) => void
}

export interface PlaceViewer {
  /** Resolves when the place can be recognised; finer detail may still be loading. Rejects if it cannot load. */
  load(placeUrl: string): Promise<Place>
  setMarkers(markers: readonly Marker[]): void
  /** The spot being answered right now, or null. */
  setDraft(position: Position | null): void
  /** While on, a single tap chooses a spot. */
  setPlacing(on: boolean): void
  /** Shows this floor and, faintly, those below. Null shows everything. */
  setFloor(floor: Floor | null): void
  /** Moves the camera. Without a view: back to the start view. */
  show(view?: View): void
  /**
   * Glides close to a spot. With `coveredBelow` the spot ends up near the upper edge of a tall screen, where
   * a sheet from below does not hide it.
   */
  focus(position: Position, coveredBelow: boolean): void
  view(): View
  /** Frees everything, including the element's content. */
  dispose(): void
}

export type CreateViewer = (element: HTMLElement, events: ViewerEvents) => PlaceViewer
