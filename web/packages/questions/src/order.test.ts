import { afterEach, expect, it, vi } from 'vitest'

import { drawOrder } from './order'

const option = (key: string, retired = false) => ({ key, label: {}, retired })

afterEach(() => {
  vi.restoreAllMocks()
})

it('puts what is offered in the order that chance gives, and leaves the list as it was', () => {
  const chance = vi.spyOn(Math, 'random')
  chance.mockReturnValueOnce(0.7).mockReturnValueOnce(0).mockReturnValueOnce(0.6).mockReturnValueOnce(0)
  const options = [option('a'), option('b'), option('old', true), option('c'), option('d')]
  expect(drawOrder(options, true)).toEqual(['c', 'a', 'd', 'b'])
  expect(options.map(({ key }) => key)).toEqual(['a', 'b', 'old', 'c', 'd'])
  expect(drawOrder(options, false)).toBeNull()
})
