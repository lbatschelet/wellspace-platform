/**
 * The official background map of swisstopo in Swiss coordinates (LV95).
 * https://docs.geo.admin.ch/visualize-data/wmts.html
 */
export type Corner = [number, number]

export interface Window {
  /** The middle, in LV95. */
  e: number
  n: number
  /** Index into `RESOLUTIONS`. */
  level: number
}

const ORIGIN: Corner = [2_420_000, 1_350_000]
const TILE_PX = 256
/** How much of a fitted window its corners may take up. The rest shows what is around. */
const FILLED = 0.85
/** Metres per pixel, by the number the service gives each zoom level. */
export const RESOLUTIONS = [
  { zoom: 15, metres: 500 },
  { zoom: 16, metres: 250 },
  { zoom: 17, metres: 100 },
  { zoom: 18, metres: 50 },
  { zoom: 19, metres: 20 },
  { zoom: 20, metres: 10 },
  { zoom: 21, metres: 5 },
  { zoom: 22, metres: 2.5 },
  { zoom: 23, metres: 2 },
  { zoom: 24, metres: 1.5 },
  { zoom: 25, metres: 1 },
  { zoom: 26, metres: 0.5 },
  { zoom: 27, metres: 0.25 },
] as const

const resolution = (window: Window) => RESOLUTIONS[window.level] ?? RESOLUTIONS[0]

export function metresPerPixel(window: Window): number {
  return resolution(window).metres
}

export interface Size {
  width: number
  height: number
}

export function toPixel(window: Window, size: Size, [e, n]: Corner): { x: number; y: number } {
  const metres = metresPerPixel(window)
  return { x: size.width / 2 + (e - window.e) / metres, y: size.height / 2 - (n - window.n) / metres }
}

export function toCorner(window: Window, size: Size, x: number, y: number): Corner {
  const metres = metresPerPixel(window)
  return [
    Math.round((window.e + (x - size.width / 2) * metres) * 100) / 100,
    Math.round((window.n - (y - size.height / 2) * metres) * 100) / 100,
  ]
}

export interface Tile {
  url: string
  x: number
  y: number
}

/** The pictures that fill the window, with their place in it. */
export function tilesFor(window: Window, size: Size): Tile[] {
  const { zoom, metres } = resolution(window)
  const span = TILE_PX * metres
  const [left, top] = toCorner(window, size, 0, 0)
  const firstColumn = Math.floor((left - ORIGIN[0]) / span)
  const firstRow = Math.floor((ORIGIN[1] - top) / span)
  const columns = Math.ceil(size.width / TILE_PX) + 1
  const rows = Math.ceil(size.height / TILE_PX) + 1
  return Array.from({ length: columns * rows }, (_, index) => {
    const column = firstColumn + (index % columns)
    const row = firstRow + Math.floor(index / columns)
    const corner: Corner = [ORIGIN[0] + column * span, ORIGIN[1] - row * span]
    return {
      url: `https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/current/2056/${zoom}/${column}/${row}.jpeg`,
      ...toPixel(window, size, corner),
    }
  })
}

/** The closest window that shows all of these corners. */
export function fit(corners: readonly Corner[], size: Size): Window {
  const [es, ns] = [corners.map(([e]) => e), corners.map(([, n]) => n)]
  const [west, east] = [Math.min(...es), Math.max(...es)]
  const [south, north] = [Math.min(...ns), Math.max(...ns)]
  const level = RESOLUTIONS.findLastIndex(
    ({ metres }) =>
      (east - west) / metres <= size.width * FILLED && (north - south) / metres <= size.height * FILLED,
  )
  return { e: (west + east) / 2, n: (south + north) / 2, level }
}

/** Square metres. */
export function area(ring: readonly Corner[]): number {
  const [e0, n0] = ring.at(-1) ?? [0, 0]
  // From the last corner, so that the numbers stay small enough to be exact.
  let [e1, n1] = [0, 0]
  let doubled = 0
  for (const [e, n] of ring) {
    const [e2, n2] = [e - e0, n - n0]
    doubled += e1 * n2 - e2 * n1
    ;[e1, n1] = [e2, n2]
  }
  return Math.abs(doubled) / 2
}
