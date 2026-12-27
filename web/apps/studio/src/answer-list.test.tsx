import type { StudioSurvey, Submission } from '@wellspace/api'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { expect, it } from 'vitest'

import { AT_NOON, DOCUMENT, many, PAGE, row, SUBMISSION, survey } from '../../../tests/answers-world'
import { around, nth } from '../../../tests/in-front'
import { answers, openStudio, SURVEY } from '../../../tests/studio-world'
import { withQuestion } from './editor/document'

const button = (name: string) => screen.getByRole('button', { name })

const STATIONS = [
  { key: 'brunnen', name: { de: 'Brunnen' }, position: null, view: null, retired: false },
  { key: 'bank', name: {}, position: null, view: null, retired: false },
]

it('[N13] shows each answer in one line, with a column for each question', async () => {
  const asks = withQuestion(DOCUMENT, {
    ...QUESTION_TYPES.text.create('old', { de: 'Früher' }),
    retired: true,
  })
  const document = { ...asks, stations: STATIONS } as StudioSurvey['document']
  const items: Submission[] = [
    { ...SUBMISSION, station: 'brunnen', approval: 'approved' },
    {
      ...{ ...SUBMISSION, id: 'a2', station: 'gone', approval: 'rejected' },
      answers: [{ question: 'wish', state: 'skipped', value: null }],
    },
    { ...SUBMISSION, id: 'a3', set_aside: 'Test', answers: [] },
  ]
  const { user } = openStudio(PAGE, {
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
    'GET /submissions': () => answers(items),
  })
  await row('Bäume')
  expect(screen.getByRole('link', { name: 'Hitze' })).toHaveAttribute(
    'href',
    '/studio/projects/p1/surveys/s1',
  )
  const words = (of: 'columnheader' | 'cell') => screen.getAllByRole(of).map((cell) => cell.textContent)
  expect(words('columnheader')).toEqual(['', 'Time', 'State', 'Place', 'Station', 'Wunsch'])
  const time = expect.stringMatching(AT_NOON) as string
  expect(words('cell')).toEqual([
    ...['', time, 'Approved', '', 'Brunnen', 'Bäume'],
    ...['', time, 'Rejected', '', 'gone', '–'],
    ...['', time, 'Set aside', '', '', ''],
  ])
  expect(screen.getAllByRole('checkbox', { name: /^Choose the answer of \d.*2027/ })).toHaveLength(3)
  await user.click(nth(screen.getAllByRole('button', { name: AT_NOON }), 0))
  const whole = around(screen.getByText('Survey version 1, answered in DE'), 'tr')
  expect(whole.getByRole('cell')).toHaveAttribute('colspan', '6')
})

it('[N15] shows on which floor each answer was given', async () => {
  const floors = [{ key: 'eg', name: { de: 'EG' }, lowest: 400, highest: 403 }]
  const { user } = openStudio(PAGE, {
    'GET /surveys/s1': () => ({ ...SURVEY, document: { ...DOCUMENT, floors } }),
    'GET /submissions': () => answers([{ ...SUBMISSION, floor: 'eg' }]),
  })
  await row('Bäume')
  const words = (of: 'columnheader' | 'cell') => screen.getAllByRole(of).map((cell) => cell.textContent)
  expect(words('columnheader')).toEqual(['', 'Time', 'State', 'Place', 'Floor', 'Wunsch'])
  expect(words('cell').slice(-2)).toEqual(['EG', 'Bäume'])
  await user.click(screen.getByRole('button', { name: AT_NOON }))
  const whole = around(screen.getByText('Survey version 1, answered in DE'), 'tr')
  expect(whole.getByRole('cell')).toHaveAttribute('colspan', '6')
})

it('leaves out the stations where there are none', async () => {
  openStudio(PAGE, { ...survey, 'GET /submissions': () => answers([SUBMISSION]) })
  await row('Bäume')
  expect(screen.getAllByRole('columnheader')).toHaveLength(5)
  expect(screen.getAllByRole('cell')).toHaveLength(5)
  expect(screen.queryByLabelText('Station')).toBeNull()
})

it('opens a line to show everything, also what is not in the survey any more', async () => {
  const item: Submission = {
    ...{ ...SUBMISSION, set_aside: 'Test' },
    answers: [
      { question: 'wish', state: 'skipped', value: null },
      { question: 'gone', state: 'untouched', value: null },
    ],
  }
  const { user } = openStudio(PAGE, { ...survey, 'GET /submissions': () => answers([item]) })
  const toggle = await screen.findByRole('button', { name: AT_NOON })
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(screen.queryByText('Not answered')).toBeNull()
  await user.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'true')
  const whole = around(screen.getByText('Not answered'), 'tr')
  expect(whole.getByText('gone')).toBeVisible()
  expect(whole.getByRole('cell')).toHaveAttribute('colspan', '5')
  expect(whole.getByText('Not touched')).toBeVisible()
  expect(whole.getByText('Set aside: Test')).toBeVisible()
  expect(whole.getByText('Survey version 1, answered in DE')).toBeVisible()
  await user.click(toggle)
  expect(screen.queryByText('Not answered')).toBeNull()
})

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
  expect(station).toHaveDisplayValue('All stations')
  expect(asked.at(-1)?.path).toBe('/api/studio/projects/p1/surveys/s1/submissions')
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
