import { afterEach, expect, it, vi } from 'vitest'

import { mixed } from './mixed'

afterEach(() => {
  vi.restoreAllMocks()
})

it('puts entries in the order that chance gives, and leaves the list as it was', () => {
  const chance = vi.spyOn(Math, 'random')
  chance.mockReturnValueOnce(0.7).mockReturnValueOnce(0).mockReturnValueOnce(0.6).mockReturnValueOnce(0)
  const items = ['a', 'b', 'c', 'd']
  expect(mixed(items)).toEqual(['c', 'a', 'd', 'b'])
  expect(items).toEqual(['a', 'b', 'c', 'd'])
})
