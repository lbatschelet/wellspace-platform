import type { StoredFile, Submission } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { around, inFront, nth } from '../../../tests/in-front'
import { later } from '../../../tests/later'
import type { Reply } from '../../../tests/server'
import { answers, AS_REVIEWER, NOON, openStudio, PROJECT, refusal, SURVEY } from '../../../tests/studio-world'
import { newSurvey, withQuestion } from './editor/document'

const button = (name: string) => screen.getByRole('button', { name })
const PAGE = '/projects/p1/surveys/s1/answers'

const DOCUMENT = withQuestion(newSurvey('Hitze'), QUESTION_TYPES.text.create('wish', { de: 'Wunsch' }))
const SUBMISSION: Submission = {
  ...{ id: 'a1', created_at: NOON, language: 'de', survey_version: 1, station: '', set_aside: null },
  ...{ approval: 'waiting', position: { e: 2_681_250, n: 1_249_250, h: 402 } },
  answers: [{ question: 'wish', state: 'answered', value: 'Bäume' }],
  files: [],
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
  openStudio(PAGE, { ...survey, 'GET /submissions': () => answers(items) })
  const first = await row('Bäume')
  expect(screen.getByRole('link', { name: 'Hitze' })).toHaveAttribute(
    'href',
    '/studio/projects/p1/surveys/s1',
  )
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
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
  expect(screen.queryByRole('link', { name: 'Download' })).toBeNull()
})

const VIEW = withQuestion(DOCUMENT, QUESTION_TYPES.photo.create('view', { de: 'Aussicht' }))
const PHOTO: StoredFile = {
  ...{ id: 'f1', question: 'view', kind: 'photo', state: 'ready' },
  ...{ removed_at: null, removed_by: null, reason: null },
}
const REMOVED = { removed_at: NOON, removed_by: 'Ada', reason: 'Gesicht' }

function photoAnswer(file: Partial<StoredFile>) {
  const value = { photo: 'f1', words: 'Ein Baum', lost: false }
  const given: Submission['answers'] = [...SUBMISSION.answers, { question: 'view', state: 'answered', value }]
  return answers([{ ...SUBMISSION, answers: given, files: [{ ...PHOTO, ...file }] }])
}

const withPhoto = (file: Partial<StoredFile>): Record<string, Reply> => ({
  'GET /surveys/s1': () => ({ ...SURVEY, document: VIEW }),
  'GET /submissions': () => photoAnswer(file),
})

it('[K6] shows the photo beside the words it came with', async () => {
  openStudio(PAGE, withPhoto({}))
  const photo = await screen.findByRole('img', { name: 'Photo of this answer' })
  expect(photo).toHaveAttribute('src', '/api/studio/projects/p1/files/f1')
  expect(screen.getByRole('link', { name: 'Photo of this answer' })).toHaveAttribute(
    'href',
    '/api/studio/projects/p1/files/f1',
  )
  expect(screen.getAllByRole('img', { name: 'Photo of this answer' })).toHaveLength(1)
  expect(screen.getByText('Photo: Ein Baum')).toBeVisible()
  expect(screen.getByText('Aussicht').parentElement).toContainElement(photo)
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('link', { name: 'Download with photos and recordings' })).toHaveAttribute(
    'href',
    '/api/studio/projects/p1/surveys/s1/download?shelf=all&files=true',
  )
})

it.each([
  ['arrived', {}, 'The photo is being prepared.'],
  ['unreadable', {}, 'The photo could not be read.'],
  ['removed', REMOVED, /^Photo removed: .*2027.* · Ada · Gesicht$/],
  ['removed', { removed_at: NOON }, /^Photo removed: [^·]*2027[^·]*$/],
] as const)('[K8] says what became of a photo that is %s', async (state, more, words) => {
  openStudio(PAGE, withPhoto({ state, ...more }))
  expect(await screen.findByText(words)).toBeVisible()
  expect(screen.queryByRole('img', { name: 'Photo of this answer' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Remove photo …' })).toBeNull()
})

it('[K8] removes a photo with a reason', async () => {
  let gone = false
  const { user, changes, asked } = openStudio(PAGE, {
    ...withPhoto({}),
    'GET /submissions': () => photoAnswer(gone ? { state: 'removed', ...REMOVED } : {}),
    'POST /removal': () => {
      gone = true
      return null
    },
  })
  await user.click(await screen.findByRole('button', { name: 'Remove photo …' }))
  await user.click(button('Close'))
  expect(screen.queryByRole('button', { name: 'Delete the photo' })).toBeNull()
  await user.click(button('Remove photo …'))
  await user.type(screen.getByLabelText('Reason'), ' ')
  expect(button('Delete the photo')).toBeDisabled()
  await user.type(screen.getByLabelText('Reason'), ' Gesicht ')
  await user.click(inFront('Delete the photo'))
  expect(await screen.findByText(/· Ada · Gesicht$/)).toBeVisible()
  expect(changes()).toEqual([['POST /projects/p1/files/f1/removal', { reason: 'Gesicht' }]])
  // Only this project is read again.
  expect(asked.filter(({ path }) => path.endsWith('/session'))).toHaveLength(1)
})

it('[V3] says why a photo could not be removed', async () => {
  const { user } = openStudio(PAGE, { ...withPhoto({}), 'POST /removal': refusal('Not now.') })
  await user.click(await screen.findByRole('button', { name: 'Remove photo …' }))
  await user.type(screen.getByLabelText('Reason'), 'x')
  await user.click(inFront('Delete the photo'))
  expect(await screen.findByText('Not now.')).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V2] reviewers see a photo, and neither remove nor download it', async () => {
  openStudio(PAGE, {
    ...withPhoto({}),
    'GET /projects/p1': () => ({ ...PROJECT, role: 'reviewer', may_download: true }),
  })
  expect(await screen.findByRole('img', { name: 'Photo of this answer' })).toBeVisible()
  expect(screen.getByRole('link', { name: 'Download' })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Download with photos and recordings' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Remove photo …' })).toBeNull()
})
