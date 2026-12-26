import type { Question } from '@wellspace/api'
import { screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'

import { microphone, noMicrophone } from '../../../tests/recorder'
import { sendForms } from '../../../tests/server'
import { open, type Setup, SPOT, SURVEY, words } from '../../../tests/survey-world'

const SAY: Question = {
  ...{ key: 'say', type: 'voice', label: { de: 'Wie ist es hier?' }, help: {}, retired: false },
  ...{ about_person: false, max_seconds: 60, max_length: 100 },
}
const VOICE = {
  survey: { questions: [...SURVEY.questions, SAY] },
  visit: { shown: [{ question: 'say', required: true }] },
}
const button = (name: string) => screen.getByRole('button', { name })

/** Opens the survey, taps a spot and gets the questions. */
async function answering(setup: Setup) {
  const app = open(setup)
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  await app.user.click(button(words.add))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await screen.findByRole('dialog', { name: words.mySpot })
  return app
}

afterEach(noMicrophone)

it('[U1] sends a recording first, and waits until it has ended', async () => {
  Element.prototype.scrollIntoView = () => undefined
  await sendForms()
  const phone = microphone()
  const app = await answering(VOICE)
  await app.user.click(button(words.voiceRecord))
  await screen.findByRole('timer')
  phone.recorder().hear('warm')
  await app.user.click(button(words.save))
  expect(screen.getByText(words.voiceRunning)).toBeVisible()
  await app.user.click(button(words.voiceStop))
  await screen.findByLabelText(words.voice)
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  const [file, answer] = app.asked.slice(-2)
  expect(file?.path).toMatch(/\/questions\/say\/files\/[0-9a-f-]{36}$/)
  expect(file?.body).toContain('Content-Type: audio/webm;codecs=opus')
  const value = { voice: file?.path.split('/').at(-1), words: null, lost: false }
  expect(answer?.body).toMatchObject({ answers: [{ question: 'say', state: 'answered', value }] })
})

it('[A17] records nothing on a shared tablet', async () => {
  microphone()
  await answering({ ...VOICE, address: { kiosk: true } })
  expect(screen.queryByRole('button', { name: words.voiceRecord })).toBeNull()
  expect(screen.getByRole('textbox', { name: 'Wie ist es hier?' })).toBeInTheDocument()
})
