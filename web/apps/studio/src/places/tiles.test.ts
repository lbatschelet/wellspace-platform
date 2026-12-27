import { expect, test } from 'vitest'

import { area, type Corner, fit, RESOLUTIONS, tilesFor, toCorner, toPixel, type Window } from './tiles'

const SIZE = { width: 720, height: 440 }
const TURBINENPLATZ: Window = { e: 2_681_400, n: 1_249_350, level: 9 }

test('a corner drawn on the map stays where it was drawn', () => {
  const corner: Corner = [2_681_330, 1_249_290]
  const { x, y } = toPixel(TURBINENPLATZ, SIZE, corner)
  expect(toCorner(TURBINENPLATZ, SIZE, x, y)).toEqual(corner)
})

test('north is up', () => {
  const north = toPixel(TURBINENPLATZ, SIZE, [2_681_400, 1_249_400])
  expect(north).toEqual({ x: 360, y: 220 - 50 / 1.5 })
})

test('the tiles cover the whole window', () => {
  const tiles = tilesFor(TURBINENPLATZ, SIZE)
  expect(Math.min(...tiles.map((tile) => tile.x))).toBeLessThanOrEqual(0)
  expect(Math.min(...tiles.map((tile) => tile.y))).toBeLessThanOrEqual(0)
  expect(Math.max(...tiles.map((tile) => tile.x))).toBeGreaterThanOrEqual(SIZE.width - 256)
  expect(Math.max(...tiles.map((tile) => tile.y))).toBeGreaterThanOrEqual(SIZE.height - 256)
})

test('tiles come from swisstopo, counted from the corner of its grid', () => {
  const [first] = tilesFor(
    { e: 2_420_000 + 128 * 5, n: 1_350_000 - 128 * 5, level: 6 },
    { width: 256, height: 256 },
  )
  expect(first?.url).toBe(
    'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/current/2056/21/0/0.jpeg',
  )
})

test('shows the whole country at a level that does not exist', () => {
  const [first] = tilesFor({ ...TURBINENPLATZ, level: 99 }, SIZE)
  expect(first?.url).toContain('/2056/15/')
})

test('measures an area whichever way round it was drawn', () => {
  const square: Corner[] = [
    [2_600_000, 1_200_000],
    [2_600_100, 1_200_000],
    [2_600_100, 1_200_100],
    [2_600_000, 1_200_100],
  ]
  expect(area(square)).toBe(10_000)
  expect(area(square.toReversed())).toBe(10_000)
  expect(area([])).toBe(0)
  expect(area(square.slice(0, 3))).toBe(5_000)
})

test.each([
  ['wide', 544, 10, 2],
  ['a little wider', 545, 10, 2.5],
  ['tall', 10, 374, 2],
  ['a little taller', 10, 375, 2.5],
])('shows all corners of a %s area as large as possible', (_, width, height, metres) => {
  const window = fit(
    [
      [2_681_000 + width, 1_249_000],
      [2_681_000, 1_249_000 + height],
    ],
    { width: 320, height: 220 },
  )
  expect([window.e, window.n]).toEqual([2_681_000 + width / 2, 1_249_000 + height / 2])
  expect(RESOLUTIONS[window.level]?.metres).toBe(metres)
})
