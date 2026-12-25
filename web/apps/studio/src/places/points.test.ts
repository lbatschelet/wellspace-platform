import { expect, test } from 'vitest'

import { complete, EMPTY_POINT, readNumber } from './points'

test.each([
  ['2’681’400.5', 2_681_400.5],
  ["2'681'400", 2_681_400],
  ['2 681 400,5', 2_681_400.5],
  ['-3', -3],
])('reads %s', (text, number) => {
  expect(readNumber(text)).toBe(number)
})

test('points are ready only when every field holds a number', () => {
  const point = { x: '0', y: '1', z: '2', e: '2681400', n: '1249300', h: '408' }
  expect(complete([point, EMPTY_POINT])).toBeNull()
  expect(complete([{ ...point, h: 'about 400' }])).toBeNull()
  expect(complete([point])).toEqual([{ model: [0, 1, 2], position: { e: 2_681_400, n: 1_249_300, h: 408 } }])
})
