import {
  Box3,
  BoxGeometry,
  Group,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  type OrthographicCamera,
  RedFormat,
  type Scene,
  Texture,
  Vector3,
  type WebGLRenderer,
  type WebGLRenderTarget,
} from 'three'
import { beforeEach, expect, it, vi } from 'vitest'

import { Shade, sunlight } from './shade'

const PLACE = new Box3(new Vector3(-50, -50, 0), new Vector3(50, 50, 20))
/** The sun in the south, half way up. */
const NOON = { azimuth: 180, height: 45 }

const renderer = { setRenderTarget: vi.fn(), render: vi.fn() }
let shade: Shade

beforeEach(() => {
  vi.clearAllMocks()
  shade = new Shade(renderer as unknown as WebGLRenderer, PLACE)
})

const drawn = () => renderer.render.mock.lastCall as [Scene, OrthographicCamera]
/** Where the sun sees this point: from 0 to 1 across, up and away. */
const seen = (x: number, y: number, z: number) =>
  new Vector3(x, y, z).applyMatrix4(shade.uniforms.uToShade.value)

it('draws once before anything is known, because an empty picture stops some graphics chips', () => {
  expect(renderer.render).toHaveBeenCalledTimes(1)
  expect(drawn()[0].children).toEqual([])
  expect(shade.uniforms.uSunny.value).toBe(false)
  // One number for each dot is enough: only the distance counts.
  const [target] = renderer.setRenderTarget.mock.calls[0] as [WebGLRenderTarget]
  expect(target.texture.format).toBe(RedFormat)
})

it('looks at the place from the sun', () => {
  shade.shine(NOON)
  const top = seen(0, 0, 10)
  const behind = seen(0, 10, 0)
  // Ten metres up and ten metres north are on one ray when the sun is half way up in the south.
  expect(behind.x).toBeCloseTo(top.x, 5)
  expect(behind.y).toBeCloseTo(top.y, 5)
  expect((behind.z - top.z) * shade.uniforms.uShadeDepth.value).toBeCloseTo(Math.hypot(10, 10), 3)
  expect(shade.uniforms.uToSun.value.toArray()).toEqual([
    expect.closeTo(0, 5),
    expect.closeTo(-Math.SQRT1_2, 5),
    expect.closeTo(Math.SQRT1_2, 5),
  ])
  shade.shine({ azimuth: 90, height: 45 })
  expect(shade.uniforms.uToSun.value.x).toBeCloseTo(Math.SQRT1_2, 5)
})

it.each([0, 45, 120, 200, 300])('sees the whole place, with the sun at %d degrees', (azimuth) => {
  for (const height of [10, 40, 90]) {
    shade.shine({ azimuth, height })
    for (const x of [-50, 50])
      for (const y of [-50, 50])
        for (const z of [0, 20])
          for (const part of seen(x, y, z).toArray()) {
            expect(part).toBeGreaterThanOrEqual(0)
            expect(part).toBeLessThanOrEqual(1)
          }
  }
})

it('lets houses and trees throw shadows, where they stand, but not the aerial image', () => {
  const [box, leaf] = [new BoxGeometry(), new Texture()]
  const house = new Mesh(box, new MeshLambertMaterial())
  house.position.set(1, 2, 3)
  const trees = new InstancedMesh(box, new MeshLambertMaterial({ map: leaf, alphaTest: 0.5 }), 2)
  trees.setMatrixAt(1, new Matrix4().makeTranslation(7, 8, 9))
  const photo = new Mesh(box, new MeshBasicMaterial({ map: new Texture() }))
  const many = new Mesh(box, [new MeshLambertMaterial()])
  const piece = new Group().add(house, trees, photo, many)
  piece.position.set(10, 0, 0)
  const place = new Group().add(piece)
  place.position.set(0, 100, 0)
  shade.cast(piece)
  shade.shine(NOON)

  const [first, second, ...others] = drawn()[0].children as [Mesh, InstancedMesh]
  expect(others).toEqual([])
  expect(new Vector3().setFromMatrixPosition(first.matrix).toArray()).toEqual([11, 102, 3])
  expect(second.count).toBe(2)
  expect(second.instanceMatrix.array).toEqual(trees.instanceMatrix.array)
  expect(second.material).toMatchObject({ map: leaf, alphaTest: 0.5 })
  for (const { matrixAutoUpdate, frustumCulled } of [first, second])
    expect([matrixAutoUpdate, frustumCulled]).toEqual([false, false])
  // What people see is not touched.
  expect(house.parent).toBe(piece)
})

it('draws the picture again only for a new sun, and then goes back to the screen', () => {
  shade.shine(NOON)
  expect(renderer.render).toHaveBeenCalledTimes(2)
  expect(renderer.setRenderTarget.mock.lastCall).toEqual([null])
  expect(shade.uniforms.uSunny.value).toBe(true)
  shade.shine(null)
  expect(renderer.render).toHaveBeenCalledTimes(2)
  expect(shade.uniforms.uSunny.value).toBe(false)
})

it('frees its picture and its materials, but not the shapes of the place', () => {
  const house = new Mesh(new BoxGeometry(), new MeshLambertMaterial())
  shade.cast(house)
  shade.shine(NOON)
  const [target] = renderer.setRenderTarget.mock.calls[0] as [WebGLRenderTarget]
  const own = (drawn()[0].children[0] as Mesh).material as MeshBasicMaterial
  const freed = [target, shade.uniforms.uShade.value, own].map((one) => vi.spyOn(one, 'dispose'))
  const kept = [house.geometry, house.material].map((one) => vi.spyOn(one, 'dispose'))
  shade.dispose()
  for (const one of freed) expect(one).toHaveBeenCalledTimes(1)
  for (const one of kept) expect(one).not.toHaveBeenCalled()
})

it.each([
  ['photo', '0.3'],
  ['thing', '1.2'],
  ['tree', '2.0'],
] as const)('lets a %s lie %s m behind what the sun sees', (kind, metres) => {
  expect(sunlight(kind)).toContain(`at.z -= ${metres} / uShadeDepth;`)
})

it('darkens the sides that are turned away from the sun only on houses', () => {
  expect(sunlight('thing')).toContain('dot(outwards, uToSun)')
  for (const kind of ['photo', 'tree'] as const) expect(sunlight(kind)).not.toContain('outwards')
})
