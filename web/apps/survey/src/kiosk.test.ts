import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { IDLE_MS, startKiosk } from './kiosk'
import { forgetful } from './memory'

beforeEach(() => {
  vi.useFakeTimers()
})
afterEach(() => vi.useRealTimers())

it('[A17] starts over after a minute without use and has written nothing down', () => {
  const reload = vi.fn()
  const memory = forgetful()
  memory.write('sent', ['private'])
  const stop = startKiosk({ unsent: false }, reload)
  vi.advanceTimersByTime(IDLE_MS - 1)
  window.dispatchEvent(new Event('pointerdown'))
  vi.advanceTimersByTime(IDLE_MS - 1)
  expect(reload).not.toHaveBeenCalled()
  vi.advanceTimersByTime(1)
  expect(reload).toHaveBeenCalledOnce()
  expect(localStorage).toHaveLength(0)
  expect(sessionStorage).toHaveLength(0)
  expect(forgetful().read('sent')).toBeNull()
  stop()
})

it('waits until the last answer has been sent', () => {
  const reload = vi.fn()
  const outbox = { unsent: true }
  const stop = startKiosk(outbox, reload)
  vi.advanceTimersByTime(3 * IDLE_MS)
  expect(reload).not.toHaveBeenCalled()
  outbox.unsent = false
  vi.advanceTimersByTime(IDLE_MS)
  expect(reload).toHaveBeenCalledOnce()
  stop()
})
