import { expect, it } from 'vitest'

import place from '../testdata/house/place.json'
import { boundaryMask, Look } from './look'
import type { Place } from './types'

it('makes a mask that is white inside the boundary and black outside', () => {
  const { data, width } = boundaryMask(place as unknown as Place).image
  const at = (row: number, column: number) => (data as Uint8Array)[row * width + column]
  expect(at(width / 2, width / 2)).toBe(255)
  // The boundary leaves a tenth of the place free on each side.
  expect([at(10, 128), at(245, 128), at(128, 10), at(128, 245)]).toEqual([0, 0, 0, 0])
  expect([at(30, 128), at(128, 225)]).toEqual([255, 255])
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
