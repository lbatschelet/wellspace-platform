import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { Choice, Field, Slider } from '.'

const slider = { label: 'Mood', min: 0, max: 100, step: 1, low: 'bad', high: 'good' }

it('shows an untouched slider in the middle without reporting a value', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  expect(screen.getByRole('slider', { name: 'Mood' })).toHaveValue('50')
  expect(onChange).not.toHaveBeenCalled()
})

it('counts a tap on the middle of a slider as an answer', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.click(screen.getByRole('slider'))
  expect(onChange).toHaveBeenCalledWith(50)
})

it('reads an error out loud', () => {
  render(
    <Field label="Name" error="Please fill in">
      <input aria-label="Name" />
    </Field>,
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Please fill in')
})

it('reports a ticked choice', () => {
  const onChange = vi.fn()
  render(
    <Choice kind="many" name="x" checked={false} onChange={onChange}>
      Shade
    </Choice>,
  )
  fireEvent.click(screen.getByRole('checkbox', { name: 'Shade' }))
  expect(onChange).toHaveBeenCalledWith(true)
})
