import { beforeEach, expect, it, vi } from 'vitest'

import { createPlanViewer } from './plan'
import { setUpScreen } from './testing'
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
  setUpScreen()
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

it('comes close to a spot, and keeps it above a sheet only on a tall screen', async () => {
  const viewer = await open()
  const spot = { ...origin, e: origin.e + 10 }
  const outline = () => element.querySelector('polygon')?.getAttribute('points')
  const before = outline()
  viewer.focus(spot, true)
  expect(outline()).not.toBe(before)
  expect(viewer.view()).toMatchObject({ target: { e: spot.e, n: spot.n }, distance: 120 })
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, 400, 800))
  viewer.focus(spot, true)
  expect(viewer.view().target.n).toBeCloseTo(spot.n - 80)
  viewer.focus(spot, false)
  expect(viewer.view().target.n).toBe(spot.n)
  viewer.show({ target: origin, distance: 50, bearing: 0 })
  viewer.focus(spot, false)
  expect(viewer.view().distance).toBe(50)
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
  const down = new PointerEvent('pointerdown', { clientX: 200, clientY: 200, bubbles: true })
  element.querySelector('[data-marker]')?.dispatchEvent(down)
  // The finger is held by the plan, so that this is where it lifts.
  point('pointerup', 200, 200)
  expect(events.onMarker).toHaveBeenCalledExactlyOnceWith('x')
  point('pointerup', 200, 200)
  expect(events.onMarker).toHaveBeenCalledOnce()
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

const point = (type: string, x: number, y: number) =>
  element
    .querySelector('svg')
    ?.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerId: 1 }))

it('moves with a finger, by as much as the finger moves', async () => {
  const capture = vi.spyOn(Element.prototype, 'setPointerCapture')
  const viewer = await open()
  point('pointermove', 300, 300)
  point('pointerdown', 200, 200)
  point('pointermove', 203, 203)
  expect(viewer.view().target).toEqual(origin)
  point('pointermove', 220, 210)
  point('pointermove', 240, 220)
  point('pointerup', 240, 220)
  expect(viewer.view().target).toEqual({ e: origin.e - 20, n: origin.n + 10, h: 400 })
  expect(capture).toHaveBeenCalledWith(1)
})

it('stops moving when the finger is taken away from it, such as by a call', async () => {
  const viewer = await open()
  point('pointerdown', 200, 200)
  point('pointercancel', 200, 200)
  point('pointermove', 300, 300)
  expect(viewer.view().target).toEqual(origin)
})

it('zooms with the wheel, but neither into nothing nor out of the country', async () => {
  const viewer = await open()
  const wheel = (deltaY: number) =>
    element.querySelector('svg')?.dispatchEvent(new WheelEvent('wheel', { deltaY }))
  wheel(-100)
  expect(viewer.view().distance).toBeCloseTo(181, 0)
  wheel(-1e5)
  expect(viewer.view().distance).toBe(5)
  wheel(1e5)
  expect(viewer.view().distance).toBe(5000)
})

it('places with a double tap at any time', async () => {
  const viewer = await open()
  const twice = () =>
    element.querySelector('svg')?.dispatchEvent(new MouseEvent('dblclick', { clientX: 200, clientY: 200 }))
  twice()
  expect(events.onPlace).toHaveBeenCalledExactlyOnceWith(origin)
  viewer.setPlacing(true)
  twice()
  expect(events.onPlace).toHaveBeenCalledOnce()
})

it('shows the spot being answered and answers on their way, until it is closed', async () => {
  const viewer = createPlanViewer(element, events)
  viewer.setMarkers([{ id: 'x', position: origin, color: 'red', label: 'Answer', waiting: true }])
  viewer.show()
  point('dblclick', 200, 200)
  expect(events.onOutside).not.toHaveBeenCalled()
  await viewer.load('/place.json')
  expect(element.querySelector('[data-marker]')).toHaveAttribute('opacity', '0.6')
  viewer.setDraft({ ...origin, e: origin.e + 10 })
  expect(element.querySelector('.plan-draft')).toHaveAttribute('cx', '220')
  viewer.setFloor({ lowest: 0, highest: 3 })
  viewer.setDraft(null)
  expect(element.querySelector('.plan-draft')).toBeNull()
  viewer.setPlacing(true)
  viewer.setPlacing(false)
  expect(element.querySelector('svg')?.style.cursor).toBe('grab')
  viewer.dispose()
  expect(element).toBeEmptyDOMElement()
})
