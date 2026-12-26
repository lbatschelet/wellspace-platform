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

it('[A14] tells the two sides of a slanted edge apart, as closely as a hand', () => {
  // Rises by 30 on 40, far from zero as Swiss coordinates are.
  const [e, n] = [2_600_000, 1_200_000]
  const slope = [
    [e, n],
    [e + 40, n + 30],
    [e, n + 30],
  ] as const
  expect(contains(slope, { e: e + 19.9, n: n + 15 })).toBe(true)
  expect(contains(slope, { e: e + 20.1, n: n + 15 })).toBe(false)
  expect(contains(slope, { e: e + 3.9, n: n + 3 })).toBe(true)
  expect(contains(slope, { e: e + 4.1, n: n + 3 })).toBe(false)
  expect(contains([...slope].reverse(), { e: e + 3.9, n: n + 3 })).toBe(true)
})

it('[A14] counts a spot on the border for one of two neighbouring areas, never for both', () => {
  const square = (e: number, n: number) =>
    [
      [e, n],
      [e + 10, n],
      [e + 10, n + 10],
      [e, n + 10],
    ] as const
  const around = [square(0, 0), square(10, 0), square(0, 10), square(10, 10)]
  for (const spot of [
    { e: 10, n: 5 },
    { e: 5, n: 10 },
    { e: 10, n: 10 },
  ])
    expect(around.filter((ring) => contains(ring, spot))).toHaveLength(1)
  // The western border belongs to an area, the eastern one to its neighbour. The server says the same.
  expect(contains(square(0, 0), { e: 0, n: 5 })).toBe(true)
  expect(contains(square(0, 0), { e: 10, n: 5 })).toBe(false)
})
