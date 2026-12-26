import type { AppText } from '@wellspace/api'
import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { inFront } from '../../../../tests/in-front'
import type { Reply } from '../../../../tests/server'
import { AS_REVIEWER, openStudio, PERSON, refusal } from '../../../../tests/studio-world'
import type { Change } from './entries'

const button = (name: string) => screen.getByRole('button', { name })
const LONG = 'No connection. Your answer is safe on this device and will be sent as soon as possible.'

/** A server that keeps the texts, as the real one does. */
function keeping(end: string): Record<string, Reply> {
  const entries: AppText[] = [
    { key: 'save', usual: { de: 'Absenden', en: 'Send' }, own: {} },
    { key: 'step', usual: { de: 'Frage {n}', en: 'Question {n}' }, own: { rm: 'Dumonda {n}' } },
    { key: 'unsent', usual: { en: LONG }, own: {} },
  ]
  return {
    [`GET ${end}`]: () => entries,
    [`PUT ${end}`]: ({ body }) => {
      for (const { key, language, text } of (body as { changes: Change[] }).changes) {
        const entry = entries.find((one) => one.key === key)
        if (entry) entry.own = { ...entry.own, [language]: text.trim() }
      }
      return null
    },
  }
}

async function writing(more: Record<string, Reply> = {}) {
  const studio = openStudio('/projects/p1/texts', { ...keeping('/projects/p1/words'), ...more })
  const send = await screen.findByLabelText('Send')
  return { ...studio, send }
}

it('[V9] says something else in one project', async () => {
  const { user, send, changes, asked } = await writing()
  expect(screen.queryByRole('alert')).toBeNull()
  expect(send).toHaveValue('')
  expect(send).toHaveAttribute('placeholder', 'Send')
  expect(send).toHaveAttribute('rows', '1')
  expect(screen.getByLabelText(LONG)).toHaveAttribute('rows', '2')
  await user.type(send, 'Go')
  await user.click(button('Save'))
  expect(await screen.findByText('Everything is saved.')).toBeVisible()
  expect(send).toHaveValue('Go')
  expect(asked.filter(({ path }) => path.endsWith('/session'))).toHaveLength(1)
  const change = { key: 'save', language: 'en', before: '', text: 'Go' }
  expect(changes()).toEqual([['PUT /projects/p1/words', { changes: [change] }]])
})

it('[V9] points out what is missing in a language', async () => {
  const { user, send } = await writing()
  expect(screen.queryByRole('switch')).toBeNull()
  const languages = screen.getByRole('combobox', { name: 'Language you are writing in' })
  await user.selectOptions(languages, 'rm')
  expect(screen.getAllByText('Not translated yet.')).toHaveLength(2)
  expect(screen.getByText('Keep {n}: the app puts numbers there.')).toBeVisible()
  await user.click(screen.getByRole('switch', { name: 'Show only missing texts (2)' }))
  expect(screen.queryByLabelText('Question {n}')).toBeNull()
  await user.type(send, 'Trametter')
  expect(screen.getAllByText('Not translated yet.')).toHaveLength(1)
  await user.type(screen.getByLabelText(LONG), 'Nagina colliaziun')
  await user.click(button('Save'))
  expect(await screen.findByLabelText('Question {n}')).toHaveValue('Dumonda {n}')
  expect(screen.queryByRole('switch')).toBeNull()
})

it('[V9] lets administrators change the texts for all projects', async () => {
  const { user, changes } = openStudio('', {
    'GET /session': () => ({ person: { ...PERSON, is_administrator: true } }),
    ...keeping('/studio/words'),
  })
  await user.click(await screen.findByRole('link', { name: 'Change the texts for all projects' }))
  expect(await screen.findByRole('heading', { name: 'App texts for all projects' })).toBeVisible()
  await user.type(screen.getByLabelText('Send'), 'Go')
  await user.click(button('Save'))
  expect(await screen.findByText('Everything is saved.')).toBeVisible()
  expect(screen.getByLabelText('Send')).toHaveValue('Go')
  expect(changes()).toHaveLength(1)
})

it('names a text by its key where nothing says what it usually is', async () => {
  await writing({
    'GET /projects/p1/words': () => [
      { key: 'save', usual: { en: 'Send' }, own: {} },
      { key: 'novel', usual: {}, own: {} },
      { key: 'fits', usual: { en: 'x'.repeat(60) }, own: {} },
    ],
  })
  expect(screen.getByLabelText('novel')).toHaveValue('')
  expect(screen.getByLabelText('x'.repeat(60))).toHaveAttribute('rows', '1')
})

it('offers the texts for all projects to nobody else', async () => {
  openStudio('')
  expect(await screen.findByRole('link', { name: /Kühle Plätze/ })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Change the texts for all projects' })).toBeNull()
})

it('[V1] keeps what was written if it cannot be saved, and asks before one leaves', async () => {
  const { user, send } = await writing({ 'PUT /projects/p1/words': refusal('That gap is missing.') })
  await user.type(send, 'Go')
  await user.click(button('Save'))
  expect(await screen.findByText('That gap is missing.')).toBeVisible()
  expect(send).toHaveValue('Go')
  expect(button('Save')).toBeEnabled()
  expect(screen.queryByRole('button', { name: /^Discard/ })).toBeNull()
  await user.click(screen.getByRole('link', { name: 'App texts' }))
  expect(screen.queryByText('Your changes will be lost.')).toBeNull()
  await user.click(screen.getByRole('link', { name: 'Changes' }))
  await user.click(inFront('Stay here'))
  expect(screen.queryByText('Your changes will be lost.')).toBeNull()
  expect(send).toHaveValue('Go')
})

it('[V1] saves once at a time, and forgets what went wrong before', async () => {
  let answer: (reply: unknown) => void = () => undefined
  const put = () =>
    new Promise((resolve) => {
      answer = resolve
    })
  const { user, send } = await writing({ 'PUT /projects/p1/words': put })
  await user.type(send, 'Go')
  await user.click(button('Save'))
  expect(button('Save')).toBeDisabled()
  answer(refusal('Not now.'))
  expect(await screen.findByText('Not now.')).toBeVisible()
  await user.click(button('Save'))
  expect(screen.queryByText('Not now.')).toBeNull()
})

it('[V1] overwrites nobody, and leaves the choice', async () => {
  const theirs = [{ key: 'save', usual: { en: 'Send' }, own: { en: 'Theirs' } }]
  let other = false
  const usual = keeping('/projects/p1/words')['GET /projects/p1/words'] as () => unknown
  const { user, send } = await writing({
    'GET /projects/p1/words': () => (other ? theirs : usual()),
    'PUT /projects/p1/words': refusal('Meanwhile.', 'x', 409),
  })
  await user.type(send, 'Mine')
  await user.click(button('Save'))
  expect(await screen.findByText('Meanwhile.')).toBeVisible()
  other = true
  await user.click(button('Discard my changes and load the other version'))
  await waitFor(() => {
    expect(send).toHaveValue('Theirs')
  })
  expect(screen.queryByText('Meanwhile.')).toBeNull()
  expect(screen.getByText('Everything is saved.')).toBeVisible()
})

it('[V2] shows reviewers every text and lets them change none', async () => {
  const { send } = await writing(AS_REVIEWER)
  expect(send).toBeDisabled()
  expect(screen.queryByRole('button', { name: 'Save' })).toBeNull()
})
