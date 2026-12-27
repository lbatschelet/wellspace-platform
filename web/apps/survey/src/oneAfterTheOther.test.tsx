import type { Question } from '@wellspace/api'
import { screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { answering, SURVEY, words } from '../../../tests/survey-world'

const button = (name: string) => screen.getByRole('button', { name })
const sent = ({ asked }: Awaited<ReturnType<typeof answering>>) =>
  asked.filter(({ method }) => method === 'PUT')

it('[U3] points out a missing answer and does not go on without it', async () => {
  const scroll = vi.fn()
  Element.prototype.scrollIntoView = scroll
  const shown = ['note', 'mood'].map((question) => ({ question, required: true }))
  const app = await answering({ visit: { shown } })
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
  await app.user.click(button(words.next))
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  expect(scroll.mock.contexts).toEqual([document.getElementById('question-note')])
  await app.user.type(screen.getByRole('textbox'), 'x')
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
  await app.user.click(button(words.next))
  expect(screen.queryByRole('textbox')).toBeNull()
  await app.user.click(button(words.save))
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  expect(sent(app)).toEqual([])
  // Going back is no reason to complain about the question before.
  await app.user.click(button(words.back))
  await app.user.clear(screen.getByRole('textbox'))
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
})

it('[U3] asks one question after the other', async () => {
  Element.prototype.scrollIntoView = vi.fn()
  const app = await answering()
  expect(screen.getByText('Frage 1 von 2')).toBeInTheDocument()
  expect(screen.getByRole('progressbar')).toHaveValue(1)
  expect(screen.queryByRole('button', { name: words.back })).toBeNull()
  expect(screen.queryByRole('textbox')).toBeNull()
  await app.user.click(button(words.next))
  await app.user.click(button(words.save))
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  await app.user.click(button(words.back))
  expect(screen.getByRole('slider')).toBeInTheDocument()
  await app.user.click(button(words.next))
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
  await app.user.type(screen.getByRole('textbox'), 'x')
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  expect(sent(app)[0]?.body).toMatchObject({ answers: [{ question: 'mood' }, { question: 'note' }] })
})

it('[U3] shows the next question from its top, however far one scrolled', async () => {
  const app = await answering()
  const body = () => screen.getByRole('progressbar').closest('.ws-dialog-body')
  const before = body()
  if (before) before.scrollTop = 80
  expect(body()).toHaveProperty('scrollTop', 80)
  await app.user.click(button(words.next))
  expect(body()).toHaveProperty('scrollTop', 0)
})

it('[U3] can be sent if no question is left', async () => {
  const app = await answering({ visit: { shown: [] } })
  expect(screen.queryByRole('progressbar')).toBeNull()
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  expect(sent(app)[0]?.body).toMatchObject({ answers: [] })
})

it('[U3] wants to know what "something else" is, also where the answer is voluntary', async () => {
  Element.prototype.scrollIntoView = vi.fn()
  const other: Question = {
    ...{
      key: 'why',
      type: 'choice',
      multiple: false,
      label: { de: 'Warum' },
      help: {},
      about_person: false,
      retired: false,
    },
    options: [{ key: 'sun', label: { de: 'Sonne' }, retired: false }],
    other: { label: { de: 'Anderes' }, max_length: 50 },
  }
  const app = await answering({
    survey: { questions: [...SURVEY.questions, other] },
    visit: {
      shown: [
        { question: 'why', required: false },
        { question: 'gone', required: true },
      ],
    },
  })
  await app.user.click(screen.getByRole('radio', { name: 'Anderes' }))
  await app.user.click(button(words.save))
  expect(screen.getByText(words.otherText)).toBeInTheDocument()
  expect(sent(app)).toEqual([])
})

it('shows no colours of the map while one answers, because they would suggest an answer', async () => {
  await answering({ survey: { marker_question: 'mood', palette: 'warmCool' } })
  expect(screen.getByRole('slider').closest('.ws-slider')?.getAttribute('style')).toBe('--at: 0.5;')
})
