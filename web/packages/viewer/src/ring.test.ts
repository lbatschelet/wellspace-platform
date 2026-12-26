import { expect, it } from 'vitest'

import { contains } from './ring'

const corner = [
  [0, 0],
  [10, 0],
  [10, 10],
  [5, 10],
  [5, 5],
  [0, 5],
] as const

it('[A14] tells inside from outside, also where the area bends inwards', () => {
  expect(contains(corner, { e: 2, n: 2 })).toBe(true)
  expect(contains(corner, { e: 8, n: 8 })).toBe(true)
  expect(contains(corner, { e: 2, n: 8 })).toBe(false)
  expect(contains(corner, { e: 11, n: 2 })).toBe(false)
  expect(contains([], { e: 0, n: 0 })).toBe(false)
})
