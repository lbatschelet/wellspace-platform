import type { StoredFile, Submission } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen } from '@testing-library/react'
import { beforeEach, expect, it } from 'vitest'

import { AT_NOON } from '../../../tests/answers-world'
import { inFront } from '../../../tests/in-front'
import type { Reply } from '../../../tests/server'
import { answers, AS_REVIEWER, NOON, openStudio, refusal, SURVEY } from '../../../tests/studio-world'
import { newSurvey, withQuestion } from './editor/document'

const FILE: StoredFile = {
  ...{ id: 'f1', question: 'say', kind: 'voice', state: 'ready' },
  ...{ removed_at: null, removed_by: null, reason: null },
}
const REMOVED = { state: 'removed', removed_at: NOON, removed_by: 'Ada', reason: 'Name' } as const
const document = withQuestion(newSurvey('Hitze'), QUESTION_TYPES.voice.create('say', { de: 'Erzähle' }))
const LISTEN = 'Listen to the recording'
let played: Blob[] = []

beforeEach(() => {
  played = []
  URL.createObjectURL = (sound) => `blob:${played.push(sound as Blob)}`
  URL.revokeObjectURL = () => undefined
})

function answer(file: Partial<StoredFile> = {}) {
  const submission: Submission = {
    ...{
      id: 'a1',
      created_at: NOON,
      language: 'de',
      survey_version: 1,
      station: '',
      floor: '',
      set_aside: null,
    },
    ...{ approval: 'waiting', position: { e: 2_681_250, n: 1_249_250, h: 402 } },
    answers: [{ question: 'say', state: 'answered', value: { voice: 'f1', words: 'Warm', lost: false } }],
    files: [{ ...FILE, ...file }],
  }
  return answers([submission])
}

async function open(replies: Record<string, Reply> = {}) {
  const studio = openStudio('/projects/p1/surveys/s1/answers', {
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
    'GET /submissions': () => answer(),
    'GET /files/f1': new Response('warm and loud'),
    ...replies,
  })
  await studio.user.click(await screen.findByRole('button', { name: AT_NOON }))
  return studio
}

it('[K6] plays a recording beside the words it came with, and fetches it only then', async () => {
  const { user, asked } = await open()
  const listen = await screen.findByRole('button', { name: LISTEN })
  expect(screen.getAllByText('Voice memo: Warm')).toHaveLength(2)
  expect(asked.some(({ path }) => path.includes('/files/'))).toBe(false)
  await user.click(listen)
  expect(await screen.findByLabelText('Recording of this answer')).toHaveAttribute('src', 'blob:1')
  await expect(played[0]?.text()).resolves.toBe('warm and loud')
  expect(asked.at(-1)?.path).toBe('/api/studio/projects/p1/files/f1')
  expect(screen.queryByRole('button', { name: LISTEN })).toBeNull()
  expect(screen.queryByRole('img')).toBeNull()
  expect(screen.getByRole('link', { name: 'Download with photos and recordings' })).toBeVisible()
})

it('[V3] says why a recording cannot be heard', async () => {
  const { user } = await open({ 'GET /files/f1': refusal('Not now.') })
  await user.click(await screen.findByRole('button', { name: LISTEN }))
  expect(await screen.findByText('Not now.')).toBeVisible()
  expect(screen.getByRole('button', { name: LISTEN })).toBeEnabled()
})

it.each([
  [{ state: 'arrived' }, 'The recording is being prepared.'],
  [{ state: 'unreadable' }, 'The recording could not be read.'],
  [REMOVED, /^Recording removed: .*2027.* · Ada · Name$/],
] as const)('[K8] says what became of a recording: %o', async (file, words) => {
  await open({ 'GET /submissions': () => answer(file) })
  expect(await screen.findByText(words)).toBeVisible()
  expect(screen.queryByRole('button', { name: LISTEN })).toBeNull()
})

it('[K8] removes a recording with a reason', async () => {
  let gone = false
  const { user, changes } = await open({
    'GET /submissions': () => answer(gone ? REMOVED : {}),
    'POST /removal': () => {
      gone = true
      return null
    },
  })
  await user.click(await screen.findByRole('button', { name: 'Remove recording …' }))
  expect(screen.getByText('Delete this recording for good?')).toBeVisible()
  expect(screen.getByText(/says who removed the recording and why/)).toBeVisible()
  expect(screen.getByPlaceholderText('Reason, for example: a name is mentioned')).toBeVisible()
  await user.type(screen.getByLabelText('Reason'), 'Name')
  await user.click(inFront('Delete the recording'))
  expect(await screen.findByText(/· Ada · Name$/)).toBeVisible()
  expect(changes()).toEqual([['POST /projects/p1/files/f1/removal', { reason: 'Name' }]])
})

it('[V2] reviewers listen to a recording, and do not remove it', async () => {
  await open(AS_REVIEWER)
  expect(await screen.findByRole('button', { name: LISTEN })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Remove recording …' })).toBeNull()
})
