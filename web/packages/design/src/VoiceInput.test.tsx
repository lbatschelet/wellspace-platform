import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { VoiceInput, type VoiceInputProps } from './VoiceInput'

const does = { onRecord: vi.fn(), onStop: vi.fn(), onRemove: vi.fn() }
const forgotten = vi.fn()

beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers()
  URL.createObjectURL = (sound) => `blob:${(sound as Blob).size}`
  URL.revokeObjectURL = forgotten
})
afterEach(() => vi.useRealTimers())

const input = (props: Partial<VoiceInputProps>) => (
  <VoiceInput
    {...does}
    {...{ recordLabel: 'Record', stopLabel: 'Stop', removeLabel: 'Remove', name: 'Memo' }}
    {...{ longest: 65, sound: null, ...props }}
  />
)
const pass = (time: number) => {
  act(() => {
    vi.advanceTimersByTime(time)
  })
}
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))

it('starts and stops with one and the same button, so that the keyboard stays on it', () => {
  const { rerender } = render(input({}))
  const button = screen.getByRole('button', { name: 'Record' })
  expect(screen.queryByRole('timer')).toBeNull()
  press('Record')
  expect(does.onRecord).toHaveBeenCalledOnce()
  expect(does.onStop).not.toHaveBeenCalled()
  const before = button.innerHTML
  rerender(input({ sound: 'recording' }))
  expect(screen.getByRole('button', { name: 'Stop' })).toBe(button)
  expect(button.querySelector('path')).not.toBeNull()
  expect(button.innerHTML.replace('Stop', 'Record')).not.toBe(before)
  press('Stop')
  expect(does.onStop).toHaveBeenCalledOnce()
  expect(does.onRecord).toHaveBeenCalledOnce()
})

it('cannot be pressed while the browser asks for the microphone', () => {
  render(input({ busy: true }))
  expect(screen.getByRole('button', { name: 'Record' })).toBeDisabled()
})

it('counts the seconds up to the longest time', () => {
  const { unmount } = render(input({ sound: 'recording' }))
  const time = screen.getByRole('timer')
  expect(time).toHaveTextContent('0:00 / 1:05')
  pass(9_250)
  expect(time).toHaveTextContent('0:09 / 1:05')
  pass(51_000)
  expect(time).toHaveTextContent('1:00 / 1:05')
  pass(20_000)
  expect(time).toHaveTextContent('1:05 / 1:05')
  unmount()
  expect(vi.getTimerCount()).toBe(0)
})

it('plays what it has, and lets go of it when it is removed', () => {
  const { rerender } = render(input({ sound: new Blob(['123']) }))
  expect(screen.getByLabelText('Memo')).toHaveAttribute('src', 'blob:3')
  expect(screen.getByLabelText('Memo')).toHaveAttribute('controls')
  expect(screen.queryByRole('button', { name: 'Record' })).toBeNull()
  press('Remove')
  expect(does.onRemove).toHaveBeenCalledOnce()
  rerender(input({}))
  expect(forgotten).toHaveBeenCalledWith('blob:3')
})
