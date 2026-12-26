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
  const stop = startKiosk(reload)({ unsent: false })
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
  const stop = startKiosk(reload)(outbox)
  vi.advanceTimersByTime(3 * IDLE_MS)
  expect(reload).not.toHaveBeenCalled()
  outbox.unsent = false
  vi.advanceTimersByTime(IDLE_MS)
  expect(reload).toHaveBeenCalledOnce()
  stop()
})

it('[U8] also waits for the last answer of an earlier person', () => {
  const reload = vi.fn()
  const watch = startKiosk(reload)
  const earlier = { unsent: true }
  watch(earlier)()
  const stop = watch({ unsent: false })
  vi.advanceTimersByTime(3 * IDLE_MS)
  expect(reload).not.toHaveBeenCalled()
  earlier.unsent = false
  vi.advanceTimersByTime(IDLE_MS)
  expect(reload).toHaveBeenCalledOnce()
  stop()
})

it('no longer watches once it was stopped', () => {
  const reload = vi.fn()
  startKiosk(reload)({ unsent: false })()
  window.dispatchEvent(new Event('pointerdown'))
  vi.advanceTimersByTime(IDLE_MS)
  expect(reload).not.toHaveBeenCalled()
})

it('never holds up scrolling', () => {
  const listen = vi.spyOn(window, 'addEventListener')
  startKiosk(vi.fn())({ unsent: false })()
  expect(listen).toHaveBeenCalledWith('wheel', expect.any(Function), { passive: true })
})
