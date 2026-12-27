import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'

import { Slider } from '.'

const slider = { label: 'Mood', min: 0, max: 100, step: 1, low: 'bad', high: 'good' }

const whole = () => screen.getByRole('slider').closest<HTMLElement>('.ws-slider')
const handle = () => document.querySelector('.ws-slider-handle')

it('shows no handle on an untouched slider and reports no value', () => {
  const onChange = vi.fn()
  const { rerender } = render(<Slider {...slider} value={null} onChange={onChange} />)
  expect(screen.getByRole('slider', { name: 'Mood' })).toHaveValue('50')
  expect(onChange).not.toHaveBeenCalled()
  expect(whole()).toHaveAttribute('data-touched', 'false')
  expect(handle()).toBeNull()
  rerender(<Slider {...slider} value={50} onChange={onChange} />)
  expect(whole()).toHaveAttribute('data-touched', 'true')
  expect(handle()).toBeInTheDocument()
})

/** A slider from 100 to 400 on the screen, whose handle is 60 wide. */
function onScreen(onChange: (value: number) => void) {
  function Example() {
    const [value, setValue] = useState<number | null>(null)
    const change = (next: number) => {
      onChange(next)
      setValue(next)
    }
    return <Slider {...slider} min={-100} step={5} value={value} onChange={change} />
  }
  render(<Example />)
  const input = screen.getByRole<HTMLInputElement>('slider')
  input.style.setProperty('--thumb', '60px')
  input.getBoundingClientRect = () => new DOMRect(100, 0, 300, 88)
  return input
}

it.each([
  [90, -100],
  [130, -100],
  [190, -50],
  [280, 25],
  [370, 100],
  [395, 100],
])('[A16] takes a tap at %s where the finger was, as %s', (clientX, taken) => {
  const onChange = vi.fn()
  const input = onScreen(onChange)
  const capture = vi.spyOn(input, 'setPointerCapture')
  fireEvent.pointerDown(input, { clientX, pointerId: 7 })
  expect(capture).toHaveBeenCalledWith(7)
  // The browser has an opinion of its own, on every step.
  fireEvent.change(input, { target: { value: '15' } })
  expect(onChange).not.toHaveBeenCalled()
  fireEvent.pointerUp(input, { clientX })
  expect(onChange.mock.calls).toEqual([[taken]])
  fireEvent.click(input)
  expect(onChange).toHaveBeenLastCalledWith(taken)
})

it('lets the handle follow the finger, and gives an answer only once the finger lets go', () => {
  const onChange = vi.fn()
  const input = onScreen(onChange)
  const at = () => Number(whole()?.style.getPropertyValue('--at'))
  fireEvent.pointerMove(input, { clientX: 190 })
  expect(handle()).toBeNull()
  fireEvent.pointerDown(input, { clientX: 190 })
  expect(whole()).toHaveAttribute('data-held', 'false')
  fireEvent.pointerMove(input, { clientX: 193 })
  expect(at()).toBeCloseTo(0.2625)
  expect(handle()).toBeInTheDocument()
  expect(whole()).toHaveAttribute('data-held', 'true')
  expect(onChange).not.toHaveBeenCalled()
  fireEvent.pointerUp(input, { clientX: 280 })
  expect(onChange.mock.calls).toEqual([[25]])
  expect(at()).toBeCloseTo(0.625)
  expect(whole()).toHaveAttribute('data-held', 'false')
  fireEvent.pointerMove(input, { clientX: 130 })
  expect(at()).toBeCloseTo(0.625)
  // From then on the keyboard counts again.
  fireEvent.change(input, { target: { value: '30' } })
  expect(onChange).toHaveBeenLastCalledWith(30)
})

it('gives no answer if the finger scrolls the page', () => {
  const onChange = vi.fn()
  const input = onScreen(onChange)
  fireEvent.pointerDown(input, { clientX: 190 })
  fireEvent.pointerMove(input, { clientX: 193 })
  fireEvent.pointerCancel(input)
  fireEvent.pointerMove(input, { clientX: 280 })
  expect(handle()).toBeNull()
  expect(onChange).not.toHaveBeenCalled()
})

it('says what to do, to the eye and to a screen reader', () => {
  const { rerender } = render(<Slider {...slider} value={null} onChange={vi.fn()} hint="Tap the scale" />)
  expect(screen.getByText('Tap the scale')).toBeVisible()
  expect(screen.getByRole('slider')).toHaveAccessibleDescription('Tap the scale')
  rerender(<Slider {...slider} value={null} onChange={vi.fn()} />)
  expect(document.querySelector('.ws-slider-hint')).toBeNull()
})

it('counts the click of a screen reader as an answer', () => {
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
