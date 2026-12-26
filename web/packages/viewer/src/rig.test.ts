import { Vector2, Vector3 } from 'three'
import { beforeEach, expect, it } from 'vitest'

import { type Pixel, Rig } from './rig'

const middle = { x: 200, y: 350 }
let rig: Rig

/** Where the ground at height 0 is seen at this pixel. */
function ground(at: Pixel): Vector3 {
  const { origin, direction } = rig.ray(at).ray
  return origin.clone().addScaledVector(direction, -origin.z / direction.z)
}

beforeEach(() => {
  rig = new Rig()
  rig.limit(new Vector2(-100, -100), new Vector2(100, 100))
  rig.resize({ x: 400, y: 700 })
  rig.look(new Vector3(10, 20, 0), 80, 0)
})

it('shows the target in the middle of the screen', () => {
  expect(ground(middle).distanceTo(rig.target)).toBeLessThan(0.001)
  expect(rig.project(rig.target)?.x).toBeCloseTo(200)
})

it('has north at the top, and east at the top after a quarter turn', () => {
  expect(ground({ x: 200, y: 100 }).y).toBeGreaterThan(rig.target.y + 10)
  rig.look(rig.target, 80, Math.PI / 2)
  expect(ground({ x: 200, y: 100 }).x).toBeGreaterThan(rig.target.x + 10)
})

it('keeps the ground under the finger while dragging', () => {
  const before = ground({ x: 150, y: 300 })
  rig.drag({ x: 150, y: 300 }, { x: 180, y: 380 })
  expect(ground({ x: 180, y: 380 }).distanceTo(before)).toBeLessThan(0.001)
})

it.each([
  [
    'zooming',
    (at: Pixel) => {
      rig.zoom(0.5, at)
    },
  ],
  [
    'turning',
    (at: Pixel) => {
      rig.turn(0.4, at)
    },
  ],
])('keeps the ground under the fingers while %s', (_, change) => {
  const at = { x: 120, y: 500 }
  const before = ground(at)
  change(at)
  expect(ground(at).distanceTo(before)).toBeLessThan(0.001)
})

it('never loses the place, however far one drags or zooms out', () => {
  for (let i = 0; i < 20; i++) rig.drag({ x: 200, y: 200 }, { x: 200, y: 600 })
  expect(rig.target.y).toBe(100)
  rig.zoom(1000, middle)
  expect(rig.distance).toBeLessThan(1000)
  rig.zoom(0.000001, middle)
  expect(rig.distance).toBeGreaterThan(5)
})

it('does not draw what is behind the camera', () => {
  expect(rig.project(rig.camera.position.clone().add(new Vector3(0, -50, 20)))).toBeNull()
})

it('stays where it is when one drags the sky', () => {
  // Level with the ground: seen from there, the upper half of the screen is sky.
  rig.resize({ x: 400, y: 0 })
  rig.resize({ x: 400, y: 700 })
  rig.camera.fov = 120
  rig.look(new Vector3(10, 20, 0), 80, 0)
  const sky = { x: 200, y: 0 }
  rig.drag(sky, middle)
  expect(rig.target).toMatchObject({ x: 10, y: 20 })
  rig.zoom(0.5, sky)
  expect(rig.target).toMatchObject({ x: 10, y: 20 })
  expect(rig.distance).toBe(40)
})
