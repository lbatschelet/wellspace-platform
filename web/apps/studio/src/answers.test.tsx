import type { Submission } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { around, inFront, nth } from '../../../tests/in-front'
import type { Reply } from '../../../tests/server'
import { AS_REVIEWER, NOON, openStudio, refusal, SURVEY } from '../../../tests/studio-world'
import { newSurvey, withQuestion } from './editor/document'

const button = (name: string) => screen.getByRole('button', { name })
const PAGE = '/projects/p1/surveys/s1/answers'

const DOCUMENT = withQuestion(newSurvey('Hitze'), QUESTION_TYPES.text.create('wish', { de: 'Wunsch' }))
const SUBMISSION: Submission = {
  ...{ id: 'a1', created_at: NOON, language: 'de', survey_version: 1, station: '', set_aside: null },
  ...{ approval: 'waiting', position: { e: 2_681_250, n: 1_249_250, h: 402 } },
  answers: [{ question: 'wish', state: 'answered', value: 'Bäume' }],
}
const many = (count: number, changes: Partial<Submission> = {}) =>
  Array.from({ length: count }, (_, index) => ({ ...SUBMISSION, id: `a${index}`, ...changes }))

const survey: Record<string, Reply> = { 'GET /surveys/s1': () => ({ ...SURVEY, document: DOCUMENT }) }

const row = async (text: string) => around(await screen.findByText(text), 'tr')

it('shows what people have answered, and where they have not', async () => {
  const items: Submission[] = [
    { ...SUBMISSION, station: 'brunnen', approval: 'approved' },
    {
      ...{ ...SUBMISSION, id: 'a2', approval: 'rejected', set_aside: 'Test' },
      answers: [
        { question: 'wish', state: 'skipped', value: null },
        { question: 'gone', state: 'untouched', value: null },
      ],
    },
  ]
  openStudio(PAGE, { ...survey, 'GET /submissions': () => ({ items, total: 2 }) })
  const first = await row('Bäume')
  expect(first.getByText('Wunsch')).toBeVisible()
  expect(first.getByText('· brunnen')).toBeVisible()
  expect(first.getByText('Approved')).toBeVisible()
  const second = await row('Not answered')
  expect(second.getByText('gone')).toBeVisible()
  expect(second.getByText('Not touched')).toBeVisible()
  expect(second.getByText('Set aside: Test')).toBeVisible()
})

it('[V8] approves, rejects, sets aside and puts back only what is chosen', async () => {
  const done = () => null
  const { user, changes } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': () => ({ items: many(3), total: 3 }),
    ...{ 'POST /approval': done, 'POST /set-aside': done, 'POST /take-back': done },
  })
  const box = async (index: number) => nth(await screen.findAllByRole('checkbox'), index)
  expect(await screen.findByText('0 chosen')).toBeVisible()
  expect(button('Approve')).toBeDisabled()
  const act = async (name: string) => {
    await user.click(button(name))
  }
  const chosen = async (count: number) => {
    expect(await screen.findByText(`${count} chosen`)).toBeVisible()
  }
  await user.click(await box(0))
  await user.click(await box(1))
  await chosen(2)
  await act('Approve')
  await chosen(0)
  await user.click(await box(3))
  await act('Reject')
  await chosen(0)
  await user.click(await box(0))
  await user.click(await box(0))
  await chosen(0)
  await user.click(await box(2))
  await act('Set aside …')
  expect(button('Set them aside')).toBeDisabled()
  await act('Close')
  await act('Set aside …')
  await user.type(screen.getByLabelText('Reason'), ' Test ')
  await user.click(inFront('Set them aside'))
  await chosen(0)
  await user.click(await box(1))
  await act('Put back')
  await chosen(0)
  expect(changes().map(([what, body]) => [String(what).split('/').at(-1), body])).toEqual([
    ['approval', { submissions: ['a1', 'a2'], approval: 'approved' }],
    ['approval', { submissions: ['a2'], approval: 'rejected' }],
    ['set-aside', { submissions: ['a1'], reason: 'Test' }],
    ['take-back', { submissions: ['a0'] }],
  ])
})

it('[V3] says why something could not be approved, and keeps the choice', async () => {
  const { user } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': () => ({ items: many(1), total: 1 }),
    'POST /approval': refusal('Not now.'),
  })
  await user.click(nth(await screen.findAllByRole('checkbox'), 1))
  await user.click(button('Approve'))
  expect(await screen.findByText('Not now.')).toBeVisible()
  expect(screen.getByText('1 chosen')).toBeVisible()
})

it('[V8] what is chosen in one list is not carried over to another', async () => {
  const { user } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': ({ query }) =>
      query.shelf === 'rejected' || query.search ? { items: [], total: 0 } : { items: many(50), total: 60 },
  })
  await user.click(nth(await screen.findAllByRole('checkbox'), 1))
  expect(screen.getByText('1 chosen')).toBeVisible()
  await user.click(button('Older'))
  expect(await screen.findByText('0 chosen')).toBeVisible()
  await user.click(nth(await screen.findAllByRole('checkbox'), 1))
  await user.click(screen.getByRole('radio', { name: 'Rejected' }))
  expect(await screen.findByText('No answers here')).toBeVisible()
  expect(screen.getByText('0 chosen')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Download “Rejected”' })).toHaveAttribute(
    'href',
    '/api/studio/projects/p1/surveys/s1/download?shelf=rejected',
  )
})

it('[V8] goes one page back when the last one is sorted out', async () => {
  let waiting = 51
  const { user, asked } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': ({ query }) => ({
      items: many(Math.min(50, waiting - Number(query.offset))),
      total: waiting,
    }),
    'POST /approval': () => {
      waiting = 50
      return null
    },
  })
  await user.click(await screen.findByRole('radio', { name: 'Waiting' }))
  await user.click(await screen.findByRole('button', { name: 'Older' }))
  await screen.findByText('51–51 of 51')
  await user.click(nth(screen.getAllByRole('checkbox'), 0))
  await user.click(button('Approve'))
  await waitFor(() => {
    expect(screen.getAllByRole('checkbox')).toHaveLength(51)
  })
  expect(asked.at(-1)?.query).toMatchObject({ shelf: 'waiting', offset: '0' })
})

it('[V8] searches once somebody has stopped typing', async () => {
  const { user, asked, view } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': ({ query }) =>
      query.search ? { items: [], total: 0 } : { items: many(1), total: 1 },
  })
  await user.type(await screen.findByLabelText('Search in the answers'), ' Baum ')
  expect(await screen.findByText('Nothing found')).toBeVisible()
  const searches = asked.filter(({ path }) => path.endsWith('/submissions')).map(({ query }) => query.search)
  expect(searches).toEqual(['', 'Baum'])
  await user.type(screen.getByLabelText('Search in the answers'), 'x')
  view.unmount()
})

it('[V2] reviewers read the answers, and change and download nothing', async () => {
  openStudio(PAGE, {
    ...survey,
    ...AS_REVIEWER,
    'GET /submissions': () => ({ items: many(1), total: 1 }),
  })
  expect(await screen.findByText('Bäume')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
  expect(screen.queryByRole('link', { name: 'Download' })).toBeNull()
})
