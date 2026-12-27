import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { many, PAGE, row, SUBMISSION, survey } from '../../../tests/answers-world'
import { inFront, nth } from '../../../tests/in-front'
import { later } from '../../../tests/later'
import { answers, AS_REVIEWER, openStudio, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })

it('[V8] approves or rejects a single answer in its line', async () => {
  const { user, changes } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': () =>
      answers([
        ...many(2),
        { ...SUBMISSION, id: 'b', approval: 'approved', created_at: '2027-06-02T12:00:00Z' },
      ]),
    'POST /approval': () => null,
  })
  const buttons = (name: RegExp) => screen.queryAllByRole('button', { name })
  await row('Approved')
  expect(buttons(/^Approve the answer of/)).toHaveLength(2)
  await user.click(nth(buttons(/^Approve the answer of/), 1))
  await waitFor(() => {
    expect(nth(buttons(/^Reject the answer of/), 0)).toBeEnabled()
  })
  await user.click(nth(buttons(/^Reject the answer of/), 0))
  expect(changes().map(([, body]) => body)).toEqual([
    { submissions: ['a1'], approval: 'approved' },
    { submissions: ['a0'], approval: 'rejected' },
  ])
})

it('[V8] takes one decision at a time, and says why one was refused', async () => {
  const said = later<Response>()
  const { user } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': () => answers(many(1)),
    'POST /approval': () => said.promise,
  })
  const approve = await screen.findByRole('button', { name: /^Approve the answer of/ })
  await user.click(approve)
  expect(approve).toBeDisabled()
  expect(screen.getByRole('button', { name: /^Reject the answer of/ })).toBeDisabled()
  said.resolve(refusal('Not now.'))
  expect(await screen.findByText('Not now.')).toBeVisible()
  expect(approve).toBeEnabled()
})

it('[V8] approves, rejects, sets aside and puts back only what is chosen', async () => {
  const done = () => null
  const { user, changes } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': () => answers(many(3)),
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
    'GET /submissions': () => answers(many(1)),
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
      query.shelf === 'rejected' || query.search
        ? answers([], 0, { rejected: 0 })
        : answers(many(50), 60, { rejected: 0 }),
  })
  await user.click(nth(await screen.findAllByRole('checkbox'), 1))
  expect(screen.getByText('1 chosen')).toBeVisible()
  await user.click(button('Older'))
  expect(await screen.findByText('0 chosen')).toBeVisible()
  await user.click(nth(await screen.findAllByRole('checkbox'), 1))
  await user.click(screen.getByRole('radio', { name: 'Rejected (0)' }))
  expect(await screen.findByText('No answers here')).toBeVisible()
  expect(screen.getByText('0 chosen')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Download “Rejected”' })).toHaveAttribute(
    'href',
    '/api/studio/projects/p1/surveys/s1/download?shelf=rejected',
  )
})

it('[V8] nothing can be chosen in a list that is about to be replaced', async () => {
  const next = later()
  const { user } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': ({ query }) => (query.shelf === 'rejected' ? next.promise : answers(many(1))),
  })
  const list = (await screen.findByRole('table')).closest('.answer-list')
  expect(list).not.toHaveAttribute('inert')
  await user.click(screen.getByRole('radio', { name: 'Rejected (1)' }))
  expect(screen.getByRole('radio', { name: 'Rejected (1)' })).toBeChecked()
  expect(list).toHaveAttribute('inert')
  next.resolve(answers(many(1, { approval: 'rejected' })))
  await waitFor(() => {
    expect(list).not.toHaveAttribute('inert')
  })
})

it('[V8] goes one page back when the last one is sorted out', async () => {
  let waiting = 51
  const { user, asked } = openStudio(PAGE, {
    ...survey,
    'GET /submissions': ({ query }) => answers(many(Math.min(50, waiting - Number(query.offset))), waiting),
    'POST /approval': () => {
      waiting = 50
      return null
    },
  })
  await user.click(await screen.findByRole('radio', { name: 'Waiting (51)' }))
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
    'GET /submissions': ({ query }) => (query.search ? answers([]) : answers(many(1))),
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
    'GET /submissions': () => answers(many(1)),
  })
  expect(await screen.findByText('Bäume')).toBeVisible()
  expect(screen.queryByRole('button', { name: /Approve/ })).toBeNull()
  expect(screen.queryByRole('link', { name: 'Download' })).toBeNull()
})
