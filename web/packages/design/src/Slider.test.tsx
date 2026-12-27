import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { Slider } from '.'

const slider = { label: 'Mood', min: 0, max: 100, step: 1, low: 'bad', high: 'good' }

it('shows no handle on an untouched slider and reports no value', () => {
  const onChange = vi.fn()
  const { rerender } = render(<Slider {...slider} value={null} onChange={onChange} />)
  const rail = () => screen.getByRole('slider').closest('.ws-slider')
  expect(screen.getByRole('slider', { name: 'Mood' })).toHaveValue('50')
  expect(onChange).not.toHaveBeenCalled()
  expect(rail()).toHaveAttribute('data-handle', 'false')
  rerender(<Slider {...slider} value={50} onChange={onChange} />)
  expect(rail()).toHaveAttribute('data-handle', 'true')
})

/** A slider from 100 to 400 on the screen, whose handle is 60 wide. */
function onScreen(value: number | null, onChange: (value: number) => void, resting = false) {
  render(<Slider {...slider} step={5} min={-100} {...{ value, onChange, resting }} />)
  const input = screen.getByRole('slider')
  input.style.setProperty('--thumb', '60px')
  input.getBoundingClientRect = () => new DOMRect(100, 0, 300, 88)
  return input
}

it.each([
  [130, -100],
  [190, -50],
  [280, 25],
  [370, 100],
  [395, 100],
])('[A16] takes the first tap at %s where the finger was, as %s', (clientX, taken) => {
  const onChange = vi.fn()
  fireEvent.click(onScreen(null, onChange), { clientX, detail: 1 })
  expect(onChange.mock.calls).toEqual([[taken]])
})

it.each([
  ['a screen reader clicks', null, false, 0, 0],
  ['the handle is there from the start', null, true, 1, 0],
  ['there is an answer', 40, false, 1, 40],
])('leaves the value to the browser if %s', (_, value, resting, detail, taken) => {
  const onChange = vi.fn()
  fireEvent.click(onScreen(value, onChange, resting), { clientX: 190, detail })
  expect(onChange.mock.calls).toEqual([[taken]])
})

it('counts a tap on the middle of a slider as an answer', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.click(screen.getByRole('slider'))
  expect(onChange).toHaveBeenCalledWith(50)
})

it('counts Enter on an untouched slider as an answer', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Enter' })
  expect(onChange).toHaveBeenCalledWith(50)
})

it('says that a slider has no answer yet, and what the answer is once it has one', () => {
  const { rerender } = render(<Slider {...slider} value={null} onChange={vi.fn()} />)
  expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', '–')
  rerender(<Slider {...slider} value={80} onChange={vi.fn()} />)
  expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', '80 (bad – good)')
})

it('counts neither other keys nor a second Enter as an answer', () => {
  const onChange = vi.fn()
  const { rerender } = render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Tab' })
  rerender(<Slider {...slider} value={50} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Enter' })
  expect(onChange).not.toHaveBeenCalled()
})
