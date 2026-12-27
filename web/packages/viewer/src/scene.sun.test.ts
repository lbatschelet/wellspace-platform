import type { Material, Mesh, Scene } from 'three'
import { beforeEach, expect, it, vi } from 'vitest'

import { createSceneViewer } from './scene'
import type { Shade } from './shade'
import { serveTestData, setUpScreen } from './testing'
import type { PlaceViewer } from './types'

/** Stands in for the graphics chip, see scene.test.ts. The sun's own pictures are kept apart. */
const drawn = vi.hoisted(() => ({
  forPeople: [] as unknown[],
  forSun: [] as unknown[],
  sees: 'people',
}))
vi.mock('three', async (original) => {
  const three = await original<typeof import('three')>()
  class WebGLRenderer {
    readonly domElement = document.createElement('canvas')
    setPixelRatio = vi.fn()
    setSize = vi.fn()
    getSize = (size: { set: (x: number, y: number) => unknown }) => size.set(400, 700)
    getPixelRatio = () => 1
    setRenderTarget = (target: unknown) => (drawn.sees = target === null ? 'people' : 'sun')
    render = (scene: unknown) => (drawn.sees === 'sun' ? drawn.forSun : drawn.forPeople).push(scene)
    dispose = vi.fn()
  }
  return { ...three, WebGLRenderer }
})

let viewer: PlaceViewer

/** What the graphics chip is told about the sun with the house it draws. */
function told(): Shade['uniforms'] {
  const materials: Material[] = []
  ;(drawn.forPeople.at(-1) as Scene).traverse((object) => {
    if ('isMesh' in object) materials.push((object as Mesh).material as Material)
  })
  const shader = { uniforms: {}, vertexShader: '', fragmentShader: '' }
  materials[0]?.onBeforeCompile(shader as never, null as never)
  return shader.uniforms as Shade['uniforms']
}
const frame = () => new Promise((resolve) => requestAnimationFrame(resolve))

beforeEach(async () => {
  Object.assign(drawn, { forPeople: [], forSun: [], sees: 'people' })
  setUpScreen()
  serveTestData()
  vi.setSystemTime('2027-06-21T11:30Z')
  viewer = createSceneViewer(document.createElement('div'), {})
  await viewer.load('/house/place.json')
  await frame()
  return () => {
    viewer.dispose()
    vi.useRealTimers()
  }
})

it('[D9] draws the place with the sun that shines on it, except on a single storey', () => {
  expect(told().uSunny.value).toBe(true)
  viewer.setFloor({ lowest: 402, highest: 405 })
  expect(told().uSunny.value).toBe(false)
  viewer.setFloor(null)
  expect(told().uSunny.value).toBe(true)
})

it('[D9] shows the sun the houses and trees of the coarse view, once', async () => {
  const last = drawn.forSun.at(-1) as Scene
  expect(last.children.length).toBeGreaterThan(1)
  const pictures = drawn.forSun.length
  viewer.show()
  await frame()
  expect(drawn.forSun).toHaveLength(pictures)
})
