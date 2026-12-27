import type { StudioSurvey } from '@wellspace/api'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { DOCUMENT, many, PAGE, row, survey } from '../../../tests/answers-world'
import { answers, openStudio, SURVEY } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })

const STATIONS = [
  { key: 'brunnen', name: { de: 'Brunnen' }, position: null, view: null, retired: false },
  { key: 'bank', name: {}, position: null, view: null, retired: false },
]

it('[N13] says how many answers lie on each shelf', async () => {
  const shelves = { all: 9, waiting: 5, approved: 3, rejected: 1, set_aside: 2 }
  openStudio(PAGE, { ...survey, 'GET /submissions': () => answers(many(1), 9, shelves) })
  await row('Bäume')
  expect(screen.getAllByRole('radio').map((shelf) => shelf.parentElement?.textContent)).toEqual([
    ...['All (9)', 'Waiting (5)', 'Approved (3)', 'Rejected (1)', 'Set aside (2)'],
  ])
})

it('[N13] lists the answers of a station or of some days, and the oldest first', async () => {
  const document = { ...DOCUMENT, stations: STATIONS } as StudioSurvey['document']
  const { user, asked } = openStudio(PAGE, {
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
    'GET /submissions': ({ query }) =>
      query.last_day ? answers([]) : answers(many(50), query.first_day ? 50 : 60),
  })
  const query = async (wanted: Record<string, string>) => {
    await waitFor(() => {
      const last = asked.filter(({ path }) => path.endsWith('/submissions')).at(-1)
      expect(last?.query).toEqual({
        limit: '50',
        offset: '0',
        search: '',
        shelf: 'all',
        oldest_first: 'false',
        ...wanted,
      })
    })
  }
  const station = await screen.findByLabelText('Station')
  await query({})
  expect(screen.queryByText(/download ignores/)).toBeNull()
  await user.selectOptions(station, 'Brunnen')
  await query({ station: 'brunnen' })
  expect(await screen.findByText('The download ignores the search and the filters.')).toBeVisible()
  await user.selectOptions(station, 'bank')
  await query({ station: 'bank' })
  await user.selectOptions(station, 'Without a station')
  await query({ station: '' })
  expect(station).toHaveDisplayValue('Without a station')
  await user.selectOptions(station, 'All stations')
  await waitFor(() => {
    expect(screen.queryByText(/download ignores/)).toBeNull()
  })
  expect(screen.getAllByRole('button', { name: /^(Newer|Older)$/ }).map((one) => one.textContent)).toEqual([
    'Newer',
    'Older',
  ])
  await user.click(button('Time'))
  await query({ oldest_first: 'true' })
  expect(screen.getByRole('columnheader', { name: 'Time' })).toHaveAttribute('aria-sort', 'ascending')
  expect(screen.getAllByRole('button', { name: /^(Newer|Older)$/ }).map((one) => one.textContent)).toEqual([
    'Older',
    'Newer',
  ])
  await user.click(button('Time'))
  expect(screen.getByRole('columnheader', { name: 'Time' })).toHaveAttribute('aria-sort', 'descending')
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '0002-07-01' } })
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2027-07-01' } })
  await query({ first_day: '2027-07-01' })
  expect(asked.some(({ query: { first_day } }) => first_day === '0002-07-01')).toBe(false)
  fireEvent.change(screen.getByLabelText('Until'), { target: { value: '2027-07-02' } })
  await query({ first_day: '2027-07-01', last_day: '2027-07-02' })
  expect(await screen.findByText('No answer fits the search and the filters.')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Until'), { target: { value: '' } })
  await waitFor(() => {
    expect(screen.queryByText('Nothing found')).toBeNull()
  })
})
