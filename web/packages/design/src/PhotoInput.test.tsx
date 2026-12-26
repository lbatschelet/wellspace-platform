import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'

import { PhotoInput } from './PhotoInput'

const FILE = new File(['x'], 'x.jpg', { type: 'image/jpeg' })
const made = vi.fn((photo: Blob) => `blob:${photo.size}`)
const forgotten = vi.fn()
const act = { onPick: vi.fn(), onRemove: vi.fn() }

beforeEach(() => {
  vi.clearAllMocks()
  URL.createObjectURL = made
  URL.revokeObjectURL = forgotten
})

const input = (photo: Blob | null) => (
  <PhotoInput {...act} {...{ photo }} takeLabel="Take" chooseLabel="Choose" removeLabel="Remove" alt="View" />
)

it('opens the camera with one button and the pictures with the other', () => {
  render(input(null))
  expect(screen.getByLabelText('Take')).toHaveAttribute('capture', 'environment')
  expect(screen.getByLabelText('Choose')).not.toHaveAttribute('capture')
  expect(screen.queryByRole('img')).toBeNull()
})

it('hands on what was picked, also the same picture twice, and nothing if there is none', async () => {
  render(input(null))
  await userEvent.upload(screen.getByLabelText('Take'), FILE)
  await userEvent.upload(screen.getByLabelText('Take'), FILE)
  expect(act.onPick.mock.calls).toEqual([[FILE], [FILE]])
  fireEvent.change(screen.getByLabelText('Choose'), { target: { files: null } })
  expect(act.onPick).toHaveBeenCalledTimes(2)
})

it('shows the photo it has, and forgets the pictures it no longer shows', async () => {
  const { rerender, unmount } = render(input(new Blob(['1'])))
  expect(screen.getByRole('img', { name: 'View' })).toHaveAttribute('src', 'blob:1')
  expect(screen.queryByLabelText('Take')).toBeNull()
  rerender(input(new Blob(['22'])))
  expect(screen.getByRole('img')).toHaveAttribute('src', 'blob:2')
  expect(forgotten).toHaveBeenCalledTimes(1)
  await userEvent.click(screen.getByRole('button', { name: 'Remove' }))
  expect(act.onRemove).toHaveBeenCalledOnce()
  unmount()
  expect(forgotten).toHaveBeenLastCalledWith('blob:2')
})
