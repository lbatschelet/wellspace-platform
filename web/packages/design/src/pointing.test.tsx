import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { Button, Dialog, PointedSpot } from '.'

it('steps aside and comes back to where one was', () => {
  const dialog = (away: boolean) => (
    <Dialog title="Your spot" closeLabel="Close" onClose={vi.fn()} away={away}>
      <Button>Point</Button>
    </Dialog>
  )
  const { rerender } = render(dialog(false))
  const button = screen.getByRole('button', { name: 'Point' })
  expect(button).not.toHaveFocus()
  button.focus()
  rerender(dialog(true))
  expect(screen.queryByRole('dialog')).toBeNull()
  button.blur()
  rerender(dialog(false))
  expect(screen.getByRole('dialog')).toHaveAttribute('open')
  expect(screen.getByRole('button', { name: 'Point' })).toHaveFocus()
})

it('shows a spot with its name and lets one take it back', () => {
  const onRemove = vi.fn()
  render(
    <PointedSpot name="Spot 1" removeLabel="Remove spot 1" onRemove={onRemove}>
      Too hot
    </PointedSpot>,
  )
  expect(screen.getByRole('group', { name: 'Spot 1' })).toHaveTextContent('Spot 1Too hot')
  fireEvent.click(screen.getByRole('button', { name: 'Remove spot 1' }))
  expect(onRemove).toHaveBeenCalledOnce()
})
