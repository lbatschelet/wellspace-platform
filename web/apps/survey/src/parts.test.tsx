import type { Survey } from '@wellspace/api'
import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { answering, SPOT, words } from '../../../tests/survey-world'

Element.prototype.scrollIntoView = () => undefined

const option = (key: string) => ({ key, label: { de: key }, retired: false })
const base = { help: {}, about_person: false, retired: false }

/** Statements on one scale, and a photo after them. */
const survey: Partial<Survey> = {
  questions: [
    {
      ...{ ...base, key: 'sound', type: 'block', label: { de: 'Klang' }, random: false, unsure: null },
      ...{ options: [option('nein'), option('ja')], statements: [option('ruhig'), option('laut')] },
    },
    { ...base, key: 'note', type: 'text', label: { de: 'Notiz' }, rows: 3, max_length: 100 },
  ],
}

const visit = (required: boolean) => ({
  shown: [
    { question: 'sound', required },
    { question: 'note', required: false },
  ],
})

it('[U1] asks every part of a question on a screen of its own and sends one answer', async () => {
  const { asked, user } = await answering({ survey, visit: visit(true) })
  const next = () => user.click(screen.getByRole('button', { name: words.next }))
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuemax', '3')

  await next()
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  await user.click(screen.getByRole('radio', { name: 'ja' }))
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
  await next()
  expect(screen.getByRole('group', { name: 'laut' })).toBeInTheDocument()
  // The first statement has an answer, but this one does not.
  await next()
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  await user.click(screen.getByRole('radio', { name: 'nein' }))
  await next()

  await user.click(screen.getByRole('button', { name: words.save }))
  await screen.findByRole('dialog', { name: words.thanks })
  const sent = asked.find(({ method }) => method === 'PUT')?.body
  expect(sent).toMatchObject({
    answers: [
      { question: 'sound', state: 'answered', value: { steps: { ruhig: 'ja', laut: 'nein' }, order: null } },
      { question: 'note', state: 'skipped', value: null },
    ],
  })
})

it('[U1] lets people leave out a part that is not required', async () => {
  const { asked, user, toLastQuestion } = await answering({ survey, visit: visit(false) })
  await user.click(screen.getByRole('button', { name: words.next }))
  await user.click(screen.getByRole('radio', { name: 'ja' }))
  await toLastQuestion()
  await user.click(screen.getByRole('button', { name: words.save }))
  await screen.findByRole('dialog', { name: words.thanks })
  expect(asked.find(({ method }) => method === 'PUT')?.body).toMatchObject({
    answers: [{ value: { steps: { laut: 'ja' }, order: null } }, {}],
  })
})

it('[U1] asks before answers are lost, but not when nothing was answered yet', async () => {
  const { user, tap } = await answering({ survey, visit: visit(false) })
  await user.click(screen.getByRole('button', { name: words.next }))
  await user.click(screen.getByRole('button', { name: words.close }))
  expect(screen.queryByRole('dialog')).toBeNull()

  await user.click(screen.getByRole('button', { name: words.add }))
  tap('onPlace', SPOT)
  await user.click(screen.getByRole('button', { name: words.confirm }))
  await user.click(screen.getByRole('radio', { name: 'ja' }))
  await user.click(screen.getByRole('button', { name: words.close }))
  expect(screen.getByRole('dialog', { name: words.discardTitle })).toBeInTheDocument()
})
