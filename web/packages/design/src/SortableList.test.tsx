import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { SortableList } from '.'

/** Three rows of 40 pixels, one below the other. */
function rows(onMove: (from: number, to: number) => void) {
  const items = ['A', 'B', 'C'].map((id) => ({ id, content: id, moveLabel: `Move ${id}` }))
  const view = render(<SortableList items={items} onMove={onMove} />)
  screen.getAllByRole('listitem').forEach((row, index) => {
    vi.spyOn(row, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, index * 40, 200, 40))
  })
  return { ...view, items }
}
const pointer = (type: string, clientY = 0) => {
  fireEvent(window, new MouseEvent(type, { clientY }))
}

it('moves a dragged thing to the row under the finger, until the finger lets go', () => {
  const onMove = vi.fn()
  rows(onMove)
  fireEvent.pointerDown(screen.getByRole('button', { name: 'Move A' }))
  pointer('pointermove', 30)
  expect(onMove).not.toHaveBeenCalled()
  pointer('pointermove', 105)
  expect(onMove).toHaveBeenCalledExactlyOnceWith(0, 2)
  pointer('pointerup')
  pointer('pointermove', 60)
  expect(onMove).toHaveBeenCalledOnce()
})

it('forgets a dragged thing that is gone', () => {
  const onMove = vi.fn()
  const { rerender, items } = rows(onMove)
  fireEvent.pointerDown(screen.getByRole('button', { name: 'Move A' }))
  rerender(<SortableList items={items.slice(1)} onMove={onMove} />)
  pointer('pointermove', 105)
  expect(onMove).not.toHaveBeenCalled()
})

it('keeps the handle in focus while moving with the keys, and leaves other keys alone', async () => {
  const onMove = vi.fn()
  rows(onMove)
  const handle = screen.getByRole('button', { name: 'Move B' })
  fireEvent.keyDown(handle, { key: 'Tab' })
  expect(onMove).not.toHaveBeenCalled()
  fireEvent.keyDown(handle, { key: 'ArrowUp' })
  expect(onMove).toHaveBeenCalledWith(1, 0)
  await waitFor(() => {
    expect(handle).toHaveFocus()
  })
})

it('moves things with the arrow keys, but not past the ends', () => {
  const onMove = vi.fn()
  const items = ['A', 'B'].map((id) => ({ id, content: id, moveLabel: `Move ${id}` }))
  render(<SortableList items={items} onMove={onMove} />)
  const handle = screen.getByRole('button', { name: 'Move A' })
  fireEvent.keyDown(handle, { key: 'ArrowUp' })
  expect(onMove).not.toHaveBeenCalled()
  fireEvent.keyDown(handle, { key: 'ArrowDown' })
  expect(onMove).toHaveBeenCalledWith(0, 1)
})
