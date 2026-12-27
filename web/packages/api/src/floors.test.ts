import { expect, it } from 'vitest'

import { type Floor, floorAt, fromTheTop } from '.'

const floor = (key: string, lowest: number): Floor => ({ key, name: {}, lowest, highest: lowest + 2.5 })
const GROUND = floor('ground', 402)
const UPPER = floor('upper', 405)
const CELLAR = floor('cellar', 399)
const FLOORS = [GROUND, UPPER, CELLAR]

it('knows on which floor something stands, also if the ground is a little uneven', () => {
  const keys = (...heights: number[]) => heights.map((h) => floorAt(FLOORS, { h })?.key)
  expect(keys(402, 401.5, 404.4)).toEqual(['ground', 'ground', 'ground'])
  expect(keys(404.5, 405, 399)).toEqual(['upper', 'upper', 'cellar'])
  // On the roof, above and below everything.
  expect(keys(407.5, 500, 398.4)).toEqual([undefined, undefined, undefined])
  expect([floorAt(FLOORS, null), floorAt(FLOORS, undefined)]).toEqual([undefined, undefined])
  expect(floorAt([{ ...GROUND, highest: 404.6 }, UPPER], { h: 404.6 })).toBe(UPPER)
})

it('sorts floors as in a lift, and leaves the list as it was', () => {
  expect(fromTheTop(FLOORS)).toEqual([UPPER, GROUND, CELLAR])
  expect(FLOORS[0]).toBe(GROUND)
})
