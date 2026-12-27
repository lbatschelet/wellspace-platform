import { Color, InstancedMesh, type Mesh, MeshLambertMaterial, type Object3D, type Scene } from 'three'
import { beforeEach, expect, it, vi } from 'vitest'

import { fetchPlace } from './fetchPlace'
import { SKY } from './paint'
import { createSceneViewer } from './scene'
import { finger, SCREEN, serveTestData, setUpScreen, tap } from './testing'
import type { Marker, PlaceViewer, Position } from './types'

/** Stands in for the graphics chip. Everything else, loading and reading the files included, is real. */
const screen = vi.hoisted(() => ({ drawn: [] as unknown[], disposed: 0, sees: 'people' }))
vi.mock('three', async (original) => {
  const three = await original<typeof import('three')>()
  class WebGLRenderer {
    readonly domElement = document.createElement('canvas')
    setPixelRatio = vi.fn()
    setSize = vi.fn()
    getSize = (size: { set: (x: number, y: number) => unknown }) => size.set(400, 700)
    getPixelRatio = () => 1
    setRenderTarget = (target: unknown) => (screen.sees = target === null ? 'people' : 'sun')
    render = (scene: unknown) => screen.sees === 'people' && screen.drawn.push(scene)
    dispose = () => screen.disposed++
  }
  return { ...three, WebGLRenderer }
})

/** The house stands on the origin of the place, 20 by 10 metres and 6 metres high, with an attic of 9. */
const house = { e: 2_681_350, n: 1_249_430, h: 402 }
const from = (e: number, n: number, h: number) => ({ e: house.e + e, n: house.n + n, h: house.h + h })
const listeners = () => ({ onPlace: vi.fn(), onOutside: vi.fn(), onMarker: vi.fn(), onProgress: vi.fn() })
/** New for every test: the view of the test before may still be loading, and must not be heard. */
let events: ReturnType<typeof listeners>
let element: HTMLElement
let viewer: PlaceViewer

function canvas(): HTMLCanvasElement {
  const found = element.querySelector('canvas')
  if (!found) throw new Error('The view has no canvas')
  return found
}
const pins = () => [...element.querySelectorAll<HTMLButtonElement>('.viewer-pin')]
const frame = () => new Promise((resolve) => requestAnimationFrame(resolve))
const marker = (id: string, position: Position): Marker => ({ id, position, color: '#336699', label: id })
const doubleTap = (x: number, y: number) => {
  tap(canvas(), x, y)
  tap(canvas(), x, y)
}

function meshes(): Mesh[] {
  const found: Mesh[] = []
  const scene = screen.drawn.at(-1) as Scene
  scene.traverseVisible((object: Object3D) => {
    if ('isMesh' in object) found.push(object as Mesh)
  })
  return found
}

/** The pixel at which the view shows this position: where it puts a marker. */
async function pixelOf(position: Position): Promise<{ x: number; y: number }> {
  viewer.setMarkers([marker('known', position)])
  await frame()
  const [x = NaN, y = NaN] = [...(pins()[0]?.style.transform.matchAll(/-?[\d.]+/g) ?? [])].map(Number)
  return { x, y }
}

beforeEach(async () => {
  events = listeners()
  Object.assign(screen, { drawn: [], disposed: 0 })
  setUpScreen()
  serveTestData()
  element = document.createElement('div')
  viewer = createSceneViewer(element, events)
  await viewer.load('/house/place.json')
  await frame()
})

it('[D4] fetches the coarse view of the whole place before any detail', async () => {
  const serve = fetch
  const asked: string[] = []
  const connection = { slow: true }
  // An address of its own: the first load of the house may still ask for details.
  vi.stubGlobal('fetch', async (input: string | URL) => {
    const [, name] = String(input).split('/slow/')
    if (name) asked.push(name)
    while (name === 'first.glb' && connection.slow) await frame()
    return serve(String(input).replace('/slow/', '/house/'))
  })
  let ready = false
  const loading = viewer.load('/slow/place.json').then(() => (ready = true))
  await vi.waitUntil(() => asked.includes('first.glb'))
  for (let pictures = 0; pictures < 20; pictures++) await frame()
  expect(asked).toEqual(['place.json', 'tileset.json', 'first.glb'])
  expect(ready).toBe(false)

  connection.slow = false
  await loading
  await vi.waitUntil(() => asked.includes('piece-1-1.glb'))
})

it('tells how much of the coarse view has arrived, and stays at all of it while details follow', async () => {
  await vi.waitFor(() => {
    expect(meshes().length).toBeGreaterThan(3)
  })
  const parts = events.onProgress.mock.calls.map(([part]) => part as number)
  expect(parts[0]).toBeLessThan(0.5)
  expect(parts).toEqual([...parts].sort((a, b) => a - b))
  expect(parts.at(-1)).toBe(1)
})

it('shows the place also where nobody listens', async () => {
  viewer = createSceneViewer(element, {})
  await expect(viewer.load('/house/place.json')).resolves.toMatchObject({ format: 1 })
})

it('[D3] gives the Swiss coordinates of the point one taps, within 10 cm', async () => {
  const known = {
    'middle of the flat roof': from(8, 5, 6),
    'corner of the attic': from(16.05, 6.05, 9),
    'meadow in front of the house': from(5, -15, 0),
    'edge of the study area': from(-39, 39, 0),
  }
  for (const view of [
    { target: from(5, 0, 0), distance: 60, bearing: 0 },
    { target: from(0, 0, 3), distance: 110, bearing: 35 },
  ]) {
    viewer.show(view)
    for (const [name, position] of Object.entries(known)) {
      const { x, y } = await pixelOf(position)
      doubleTap(x, y)
      const placed = events.onPlace.mock.lastCall?.[0] as Position
      const off = Math.hypot(placed.e - position.e, placed.n - position.n, placed.h - position.h)
      expect(off, `${name}, seen from ${view.distance} m`).toBeLessThan(0.1)
    }
  }
})

it('[A14] refuses a tap outside the boundary or into empty space at once', async () => {
  viewer.setPlacing(true)
  viewer.show({ target: from(0, 0, 0), distance: 150, bearing: 0 })
  const { x, y } = await pixelOf(from(0, -45, 0))
  tap(canvas(), x, y)
  expect(events.onOutside).toHaveBeenCalledTimes(1)
  tap(canvas(), 200, 0)
  expect(events.onOutside).toHaveBeenCalledTimes(2)
  expect(events.onPlace).not.toHaveBeenCalled()
})

it('[D7] shows the credit for the data, with its link', () => {
  const credit = element.querySelector('.viewer-credits')
  expect(credit).toHaveTextContent('© Office of Test Maps')
  expect(credit?.querySelector('a')).toHaveAttribute('href', 'https://example.com')
})

it('places with one tap only while placing', () => {
  tap(canvas(), 200, 350)
  expect(events.onPlace).not.toHaveBeenCalled()
  viewer.setPlacing(true)
  expect(canvas().style.cursor).toBe('crosshair')
  tap(canvas(), 200, 420)
  viewer.setPlacing(false)
  expect(canvas().style.cursor).toBe('grab')
  tap(canvas(), 100, 300)
  expect(events.onPlace).toHaveBeenCalledTimes(1)
})

it('takes a tap on a tree as the ground behind it', async () => {
  const crown = from(-20, -20, 5)
  viewer.show({ target: crown, distance: 40, bearing: 0 })
  await frame()
  expect(meshes().some((mesh) => mesh instanceof InstancedMesh)).toBe(true)
  doubleTap(SCREEN.x / 2, SCREEN.y / 2)
  expect((events.onPlace.mock.lastCall?.[0] as Position).h).toBeCloseTo(house.h, 1)
})

it('ignores the floors above the chosen one when tapping', async () => {
  viewer.show({ target: from(18, 8, 9), distance: 40, bearing: 0 })
  await frame()
  viewer.setFloor({ lowest: house.h, highest: house.h + 3 })
  doubleTap(SCREEN.x / 2, SCREEN.y / 2)
  expect((events.onPlace.mock.lastCall?.[0] as Position).h).toBeCloseTo(house.h, 1)
  // Heights count from the origin of the place while drawing.
  const shader = { uniforms: {}, vertexShader: '', fragmentShader: '' }
  ;(meshes()[0]?.material as MeshLambertMaterial).onBeforeCompile(shader as never, null as never)
  expect(shader.uniforms).toMatchObject({ uFloor: { value: { x: 0, y: 3 } } })
  viewer.setFloor(null)
  doubleTap(SCREEN.x / 2, SCREEN.y / 2)
  expect((events.onPlace.mock.lastCall?.[0] as Position).h).toBeCloseTo(house.h + 9, 1)
})

it('draws with simple materials that know about the boundary', () => {
  for (const { material } of meshes()) {
    expect(material).toBeInstanceOf(MeshLambertMaterial)
    const shader = {
      uniforms: {},
      vertexShader: '#include <project_vertex>',
      fragmentShader: 'void main() {',
    }
    ;(material as MeshLambertMaterial).onBeforeCompile(shader as never, null as never)
    expect(shader.uniforms).toHaveProperty('uMask')
    expect(shader.vertexShader).toContain('vPlace =')
    expect(shader.fragmentShader).toContain('discard')
  }
})

it('shows a sky above the place', () => {
  expect((screen.drawn.at(-1) as Scene).background).toEqual(new Color(SKY))
})

it('opens a marker, or comes closer when several are merged', async () => {
  viewer.setMarkers([
    marker('one', from(-30, -30, 0)),
    marker('two', from(30, 30, 0)),
    marker('three', from(30.1, 30, 0)),
  ])
  await frame()
  expect(pins().map((pin) => pin.getAttribute('aria-label'))).toEqual(['one', '2 × two'])
  pins()[0]?.click()
  expect(events.onMarker).toHaveBeenCalledExactlyOnceWith('one')
  const before = viewer.view().distance
  pins()[1]?.click()
  expect(viewer.view().distance).toBeLessThan(before)
  expect(viewer.view().target.e).toBeCloseTo(house.e + 30.05)
  expect(events.onMarker).toHaveBeenCalledTimes(1)
})

it('shows the spot being answered until it is taken away', async () => {
  const draft = element.querySelector<HTMLElement>('.viewer-draft')
  viewer.setDraft(from(0, 0, 0))
  await frame()
  expect(draft?.hidden).toBe(false)
  viewer.setDraft(null)
  await frame()
  expect(draft?.hidden).toBe(true)
})

it('glides close to a spot, until a finger takes over', async () => {
  viewer.show({ target: from(0, 0, 0), distance: 200, bearing: 0 })
  viewer.focus(from(10, 5, 0), false)
  await frame()
  finger(canvas(), 'down', 200, 300)
  finger(canvas(), 'move', 200, 340)
  const { distance } = viewer.view()
  for (let pictures = 0; pictures < 5; pictures++) await frame()
  expect(viewer.view().distance).toBe(distance)
  viewer.setMarkers([marker('spot', from(10, 5, 0))])
  viewer.focus(from(10, 5, 0), false)
  await vi.waitFor(() => {
    expect(pins()[0]?.style.transform).toBe('translate(200px, 350px)')
  })
  expect(viewer.view().distance).toBeCloseTo(120)
  expect(viewer.view().target).toMatchObject({ e: house.e + 10, n: house.n + 5 })
})

it.each(['show', 'dispose'] as const)('stops gliding on %s', async (interrupt) => {
  viewer.show({ target: from(0, 0, 0), distance: 200, bearing: 0 })
  viewer.focus(from(10, 5, 0), false)
  await frame()
  viewer[interrupt]()
  const still = viewer.view()
  for (let pictures = 0; pictures < 5; pictures++) await frame()
  expect(viewer.view()).toEqual(still)
})

it('goes to a view, says where it is, and returns to the start', () => {
  const view = { target: from(10, -5, 0), distance: 50, bearing: 270 }
  viewer.show(view)
  expect(viewer.view().bearing).toBeCloseTo(270)
  expect(viewer.view()).toMatchObject({ target: view.target, distance: 50 })
  viewer.show()
  expect(viewer.view().distance).toBe(104)
})

it('draws nothing while nothing changes, which saves the battery', async () => {
  await vi.waitFor(async () => {
    const before = screen.drawn.length
    await new Promise((resolve) => setTimeout(resolve, 100))
    expect(screen.drawn).toHaveLength(before)
  })
  const before = screen.drawn.length
  finger(canvas(), 'down', 200, 300)
  finger(canvas(), 'move', 200, 340)
  finger(canvas(), 'move', 200, 380)
  await frame()
  expect(screen.drawn).toHaveLength(before + 1)
})

it('says so when the place or its model cannot be loaded', async () => {
  await expect(viewer.load('/nowhere/place.json')).rejects.toThrow('404')
  const place = await fetchPlace('/house/place.json')
  vi.stubGlobal('fetch', (url: string) =>
    Promise.resolve(url === '/broken.json' ? Response.json(place) : new Response('', { status: 404 })),
  )
  await expect(viewer.load('/broken.json')).rejects.toThrow()
})

it('shows the bare area of a place without a model, and places there too', async () => {
  const place = await fetchPlace('/house/place.json')
  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({ ...place, tileset: null })))
  await viewer.load('/bare.json')
  await frame()
  expect(element.querySelectorAll('.viewer-credits')).toHaveLength(1)
  doubleTap(SCREEN.x / 2, SCREEN.y / 2)
  expect((events.onPlace.mock.lastCall?.[0] as Position).e).toBeCloseTo(house.e)
})

it('frees everything when it is closed', async () => {
  viewer.dispose()
  const before = screen.drawn.length
  viewer.show()
  await frame()
  expect(screen.disposed).toBe(1)
  expect(screen.drawn).toHaveLength(before)
  expect(element).toBeEmptyDOMElement()
})

it('leaves nothing of the place before', async () => {
  const place = await fetchPlace('/house/place.json')
  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({ ...place, tileset: null })))
  await viewer.load('/bare.json')
  await viewer.load('/bare.json')
  await frame()
  expect(meshes()).toHaveLength(1)
})

it('starts nothing when it is closed while loading', async () => {
  const other = createSceneViewer(element, events)
  tap(canvas(), 200, 350)
  doubleTap(200, 350)
  expect(events.onOutside).not.toHaveBeenCalled()
  other.show()
  other.setFloor({ lowest: house.h, highest: house.h + 3 })
  const loading = other.load('/house/place.json')
  other.dispose()
  await expect(loading).resolves.toMatchObject({ format: 1 })
  expect(element).toBeEmptyDOMElement()
})
