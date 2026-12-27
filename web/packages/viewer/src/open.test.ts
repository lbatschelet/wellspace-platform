import { beforeEach, expect, it, vi } from 'vitest'

import { createViewer } from './open'

const origin = { e: 2_600_000, n: 1_200_000, h: 400 }
const ATTIC = { lowest: 408, highest: 411 }
const place = {
  format: 1,
  origin,
  boundary: [
    [2_599_950, 1_199_950],
    [2_600_050, 1_199_950],
    [2_600_050, 1_200_050],
  ],
  extent: { min: origin, max: origin },
  tileset: null as string | null,
  credits: [{ text: 'Test' }],
  start_view: { target: origin, distance: 200, bearing: 0 },
  size: { first_view_bytes: 0, total_bytes: 0 },
}
const scene = vi.hoisted(() => ({ create: vi.fn() }))
vi.mock('./scene', () => ({ createSceneViewer: scene.create }))

/** A view that only notes what it is asked for. */
function standIn() {
  return {
    load: () => Promise.resolve(place),
    setMarkers: vi.fn(),
    setDraft: vi.fn(),
    setPlacing: vi.fn(),
    setFloor: vi.fn(),
    show: vi.fn(),
    focus: vi.fn(),
    view: () => place.start_view,
    dispose: vi.fn(),
  }
}

let element: HTMLElement
function device(tileset: string | null, webgl: boolean) {
  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({ ...place, tileset })))
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(webgl ? ({} as never) : null)
}

beforeEach(() => {
  vi.clearAllMocks()
  scene.create.mockReturnValue(standIn())
  element = document.createElement('div')
})

it('shows a flat plan of a place without a model', async () => {
  device(null, true)
  await createViewer(element, {}).load('/place.json')
  expect(element.querySelector('svg')).not.toBeNull()
  expect(scene.create).not.toHaveBeenCalled()
})

it('shows a flat plan on a device that cannot draw 3D', async () => {
  device('tileset.json', false)
  await createViewer(element, {}).load('/place.json')
  expect(element.querySelector('svg')).not.toBeNull()
})

it('shows the 3D view, with everything asked for while it was loading', async () => {
  device('tileset.json', true)
  const viewer = createViewer(element, {})
  const loading = viewer.load('/place.json')
  viewer.setMarkers([{ id: 'a', position: origin, color: 'red', label: 'A' }])
  viewer.setDraft(origin)
  viewer.setPlacing(true)
  viewer.setFloor(ATTIC)
  await loading
  const inner = scene.create.mock.results[0]?.value as ReturnType<typeof standIn>
  expect(inner.setMarkers).toHaveBeenCalledWith([expect.objectContaining({ id: 'a' })])
  expect(inner.setDraft).toHaveBeenCalledWith(origin)
  expect(inner.setPlacing).toHaveBeenCalledWith(true)
  expect(inner.setFloor).toHaveBeenCalledWith(ATTIC)
})

it('tells how far it is: first the code of the 3D view, then the place', async () => {
  device('tileset.json', true)
  const onProgress = vi.fn()
  await createViewer(element, { onProgress }).load('/place.json')
  const inner = scene.create.mock.lastCall?.[1] as { onProgress: (part: number) => void }
  inner.onProgress(0.5)
  inner.onProgress(1)
  const parts = onProgress.mock.calls.map(([part]) => (part as number).toFixed(2))
  expect(parts).toEqual(['0.30', '0.65', '1.00'])
})

it('needs nobody who wants to know how far it is', async () => {
  device('tileset.json', true)
  await createViewer(element, {}).load('/place.json')
  const inner = scene.create.mock.lastCall?.[1] as { onProgress: (part: number) => void }
  expect(() => {
    inner.onProgress(0.5)
  }).not.toThrow()
})

it('starts nothing after it was closed', async () => {
  device('tileset.json', true)
  const viewer = createViewer(element, {})
  const loading = viewer.load('/place.json')
  viewer.dispose()
  await loading
  expect(scene.create).not.toHaveBeenCalled()
})

it('shows the view that was asked for while it was loading, but only once', async () => {
  device('tileset.json', true)
  const viewer = createViewer(element, {})
  expect(() => viewer.view()).toThrow('Nothing is shown yet')
  viewer.focus(origin, true)
  const loading = viewer.load('/place.json')
  const view = { target: origin, distance: 20, bearing: 0 }
  viewer.show(view)
  await loading
  const inner = scene.create.mock.results[0]?.value as ReturnType<typeof standIn>
  expect(inner.show).toHaveBeenCalledExactlyOnceWith(view)
  expect(viewer.view()).toBe(place.start_view)
  await viewer.load('/other.json')
  expect(inner.dispose).toHaveBeenCalledOnce()
  expect(inner.show).toHaveBeenCalledOnce()
})

it('hands everything on once there is a view', async () => {
  device('tileset.json', true)
  const viewer = createViewer(element, {})
  await viewer.load('/place.json')
  const inner = scene.create.mock.results[0]?.value as ReturnType<typeof standIn>
  viewer.setMarkers([])
  viewer.setDraft(origin)
  viewer.setPlacing(true)
  viewer.setFloor(ATTIC)
  viewer.show()
  viewer.focus(origin, true)
  viewer.dispose()
  expect(inner.setMarkers).toHaveBeenLastCalledWith([])
  expect(inner.setDraft).toHaveBeenLastCalledWith(origin)
  expect(inner.setPlacing).toHaveBeenLastCalledWith(true)
  expect(inner.setFloor).toHaveBeenLastCalledWith(ATTIC)
  expect(inner.show).toHaveBeenCalledOnce()
  expect(inner.focus).toHaveBeenCalledExactlyOnceWith(origin, true)
  expect(inner.dispose).toHaveBeenCalledOnce()
})
