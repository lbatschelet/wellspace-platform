import { fireEvent, render, screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { expect, it } from 'vitest'

import { nth } from '../../../../tests/in-front'
import { DaysChart } from './DaysChart'

const on = (day: string, answers: number) => ({ first: day, last: day, answers })
const FOUR = [on('2027-06-01', 2), on('2027-06-02', 5), on('2027-06-03', 0), on('2027-06-04', 5)]
const bars = () => [...document.querySelectorAll<HTMLElement>('[data-span]')]
const ends = () => document.querySelector('.days-ends')

it('[V11] draws every number to the same scale and names the first of the highest', () => {
  render(<DaysChart spans={FOUR} />)
  expect(screen.getByText('Most on 2 Jun 2027: 5 answers')).toBeVisible()
  const heights = bars().map((bar) => bar.querySelector('i')?.style.height)
  expect(heights).toEqual(['40%', '100%', '0%', '100%'])
  expect(ends()).toHaveTextContent(/^1 Jun 20274 Jun 2027$/)
})

it('says the number of the day that is pointed at, on a phone until another one is', async () => {
  render(<DaysChart spans={FOUR} />)
  const user = userEvent.setup()
  const first = nth(bars(), 0)
  const chart = first.closest('.days-bars') ?? first
  await user.hover(first)
  expect(screen.getByText('1 Jun 2027: 2 answers')).toBeVisible()
  // A finger leaves at once.
  fireEvent.pointerLeave(chart, { pointerType: 'touch' })
  expect(screen.getByText('1 Jun 2027: 2 answers')).toBeVisible()
  await user.unhover(first)
  expect(screen.getByText('Most on 2 Jun 2027: 5 answers')).toBeVisible()
})

it('names both ends of a week', () => {
  const { rerender } = render(<DaysChart spans={[on('2027-06-04', 5)]} />)
  expect(ends()).toHaveTextContent(/^4 Jun 2027$/)
  const weeks = [
    { first: '2027-01-04', last: '2027-01-10', answers: 9 },
    { first: '2027-01-11', last: '2027-01-17', answers: 1 },
  ]
  rerender(<DaysChart spans={weeks} />)
  expect(screen.getByText('Most on 4 Jan 2027 to 10 Jan 2027: 9 answers')).toBeVisible()
  expect(ends()).toHaveTextContent(/^4 Jan 202717 Jan 2027$/)
})
