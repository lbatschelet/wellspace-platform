import { beforeEach, expect, it, vi } from 'vitest'

import { createPlanViewer } from './plan'
import type { Place } from './types'

const origin = { e: 2_600_000, n: 1_200_000, h: 400 }
const place: Place = {
  format: 1,
  origin,
  boundary: [
    [2_599_950, 1_199_950],
    [2_600_050, 1_199_950],
    [2_600_050, 1_200_050],
    [2_599_950, 1_200_050],
  ],
  extent: { min: origin, max: origin },
  tileset: null,
  credits: [{ text: 'Test' }],
  start_view: { target: origin, distance: 200, bearing: 0 },
  floors: [],
  size: { first_view_bytes: 0, total_bytes: 0 },
}
const events = { onPlace: vi.fn(), onOutside: vi.fn(), onMarker: vi.fn() }
let element: HTMLElement

function tap(x: number, y: number, target: Element | null = element.querySelector('svg')) {
  for (const type of ['pointerdown', 'pointerup'])
    target?.dispatchEvent(new MouseEvent(type, { clientX: x, clientY: y, bubbles: true }))
}

async function open() {
  const viewer = createPlanViewer(element, events)
  await viewer.load('/place.json')
  return viewer
}

beforeEach(() => {
  vi.clearAllMocks()
  element = document.createElement('div')
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.resolve(new Response(JSON.stringify(place)))),
  )
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, 400, 400))
})

it('reports the Swiss coordinate of a tap while placing', async () => {
  const viewer = await open()
  viewer.setPlacing(true)
  tap(220, 180)
  expect(events.onPlace).toHaveBeenCalledWith({ e: 2_600_010, n: 1_200_010, h: 400 })
})

it('[A14] refuses a tap outside the boundary at once', async () => {
  const viewer = await open()
  viewer.setPlacing(true)
  tap(390, 200)
  expect(events.onPlace).not.toHaveBeenCalled()
  expect(events.onOutside).toHaveBeenCalledOnce()
})

it('ignores a tap while not placing', async () => {
  await open()
  tap(200, 200)
  expect(events.onPlace).not.toHaveBeenCalled()
})

it('reports a tapped marker', async () => {
  const viewer = await open()
  viewer.setMarkers([{ id: 'x', position: origin, color: 'red', label: 'Answer' }])
  tap(200, 200, element.querySelector('[data-marker]'))
  expect(events.onMarker).toHaveBeenCalledWith('x')
})

it('goes back to the start view', async () => {
  const viewer = await open()
  viewer.show({ target: { ...origin, e: origin.e + 30 }, distance: 50, bearing: 0 })
  expect(viewer.view().distance).toBe(50)
  viewer.show()
  expect(viewer.view()).toEqual(place.start_view)
})

it('[D7] names who the data comes from', async () => {
  await open()
  expect(element).toHaveTextContent('Test')
})
