import { beforeEach, expect, it, vi } from 'vitest'

import { lasting } from './memory'

beforeEach(() => {
  localStorage.clear()
})

it('remembers beyond the page, apart from other surveys', () => {
  lasting('a:', localStorage).write('x', { deep: 1 })
  expect(lasting('a:', localStorage).read('x')).toEqual({ deep: 1 })
  expect(lasting('b:', localStorage).read('x')).toBeNull()
})

it('keeps the newest value until the page closes if the device is full', () => {
  const memory = lasting('a:', localStorage)
  memory.write('x', 'old')
  const full = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('full')
  })
  memory.write('x', 'new')
  expect(memory.read('x')).toBe('new')
  full.mockRestore()
  memory.write('x', 'newest')
  expect(lasting('a:', localStorage).read('x')).toBe('newest')
})

it('works where the browser forbids storing', () => {
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
    throw new Error('forbidden')
  })
  expect(lasting('a:', localStorage).read('x')).toBeNull()
})
