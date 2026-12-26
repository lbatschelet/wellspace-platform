import {
  BoxGeometry,
  Color,
  Group,
  InstancedMesh,
  type Material,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  MeshStandardMaterial,
  Texture,
} from 'three'
import { expect, it, vi } from 'vitest'

import place from '../testdata/house/place.json'
import { boundaryMask, Look } from './look'
import { GROUND, PAINTS, SKY } from './paint'
import type { Place } from './types'

function contrast(one: string, other: string): number {
  const light = [one, other].map((hex) => {
    const { r, g, b } = new Color(hex)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05
  })
  return Math.max(...light) / Math.min(...light)
}

it('makes a mask that is white inside the boundary and black outside', () => {
  const { data, width } = boundaryMask(place as unknown as Place).image
  const at = (row: number, column: number) => (data as Uint8Array)[row * width + column]
  expect(at(width / 2, width / 2)).toBe(255)
  // The boundary leaves a tenth of the place free on each side.
  expect([at(10, 128), at(245, 128), at(128, 10), at(128, 245)]).toEqual([0, 0, 0, 0])
  expect([at(30, 128), at(128, 225)]).toEqual([255, 255])
})

const dressed = (mesh: Mesh) => {
  new Look(place as unknown as Place).dress(mesh)
  const shader = { uniforms: {}, vertexShader: '', fragmentShader: '#include <dithering_fragment>' }
  const material = mesh.material as Material
  material.onBeforeCompile(shader as never, null as never)
  return { code: shader.fragmentShader, key: material.customProgramCacheKey() }
}

it('paints the aerial image like a map, trees in several greens, and all else in its own colour', () => {
  const shape = new BoxGeometry()
  const photo = dressed(new Mesh(shape, new MeshBasicMaterial({ map: new Texture() })))
  const tree = dressed(new InstancedMesh(shape, new MeshStandardMaterial(), 1))
  const house = dressed(new Mesh(shape, new MeshStandardMaterial({ map: new Texture() })))
  expect(photo.code).toContain(PAINTS.photo)
  expect(tree.code).toContain(PAINTS.tree)
  expect(house.code).toContain(PAINTS.thing)
  for (const { code } of [photo, tree, house]) expect(code).toContain('paint(gl_FragColor.rgb)')
  // Otherwise three.js would give all of them the first one's program.
  expect(new Set([photo.key, tree.key, house.key]).size).toBe(3)
})

it('keeps the sky and the ground light enough for the black name of the project', () => {
  for (const colour of [SKY, ...GROUND.street, ...GROUND.green])
    expect(contrast(colour, '#111111'), colour).toBeGreaterThan(7)
})

it('hides what is above the chosen floor', () => {
  const look = new Look(place as unknown as Place)
  expect(look.hides(500)).toBe(false)
  look.setFloor({ from: 0, to: 3 })
  expect([look.hides(2.9), look.hides(3.1)]).toEqual([false, true])
  look.setFloor(null)
  expect(look.hides(3.1)).toBe(false)
  look.dispose()
})

it('replaces only the heavy materials, and lets go of those', () => {
  const look = new Look(place as unknown as Place)
  const heavy = new MeshStandardMaterial({ color: '#123456' })
  const light = new MeshLambertMaterial()
  const gone = [heavy, light].map((material) => vi.spyOn(material, 'dispose'))
  const [a, b, c] = [
    new Mesh(undefined, heavy),
    new Mesh(undefined, light),
    new Mesh(undefined, [heavy, light]),
  ]
  look.dress(new Group().add(a, b, c))
  expect(a.material).toBeInstanceOf(MeshLambertMaterial)
  expect((a.material as unknown as MeshLambertMaterial).color).toEqual(heavy.color)
  expect(b.material).toBe(light)
  expect(c.material).toEqual([heavy, light])
  expect(gone.map((dispose) => dispose.mock.calls.length)).toEqual([1, 0])
  expect(light.customProgramCacheKey()).toBe('place thing')
})
