import type { StoredFile, Submission } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { AT_NOON, DOCUMENT, PAGE, SUBMISSION } from '../../../tests/answers-world'
import { inFront } from '../../../tests/in-front'
import type { Reply } from '../../../tests/server'
import { answers, NOON, openStudio, PROJECT, refusal, SURVEY } from '../../../tests/studio-world'
import { withQuestion } from './editor/document'

const button = (name: string) => screen.getByRole('button', { name })

const unfold = async (user: ReturnType<typeof openStudio>['user']) => {
  await user.click(await screen.findByRole('button', { name: AT_NOON }))
}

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
  const { user } = openStudio(PAGE, withPhoto({}))
  await unfold(user)
  const photo = await screen.findByRole('img', { name: 'Photo of this answer' })
  expect(photo).toHaveAttribute('src', '/api/studio/projects/p1/files/f1')
  expect(screen.getByRole('link', { name: 'Photo of this answer' })).toHaveAttribute(
    'href',
    '/api/studio/projects/p1/files/f1',
  )
  expect(screen.getAllByRole('img', { name: 'Photo of this answer' })).toHaveLength(1)
  expect(screen.getAllByText('Photo: Ein Baum')).toHaveLength(2)
  expect(screen.getByText('Aussicht', { selector: 'dt' }).parentElement).toContainElement(photo)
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
  const { user } = openStudio(PAGE, withPhoto({ state, ...more }))
  await unfold(user)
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
  await unfold(user)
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
  await unfold(user)
  await user.click(await screen.findByRole('button', { name: 'Remove photo …' }))
  await user.type(screen.getByLabelText('Reason'), 'x')
  await user.click(inFront('Delete the photo'))
  expect(await screen.findByText('Not now.')).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V2] reviewers see a photo, and neither remove nor download it', async () => {
  const { user } = openStudio(PAGE, {
    ...withPhoto({}),
    'GET /projects/p1': () => ({ ...PROJECT, role: 'reviewer', may_download: true }),
  })
  await unfold(user)
  expect(await screen.findByRole('img', { name: 'Photo of this answer' })).toBeVisible()
  expect(screen.getByRole('link', { name: 'Download' })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Download with photos and recordings' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Remove photo …' })).toBeNull()
})
