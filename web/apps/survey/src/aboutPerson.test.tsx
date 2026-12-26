import type { NewSubmission, Survey } from '@wellspace/api'
import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { inFront } from '../../../tests/in-front'
import type { Sent } from './outbox'
import { open, type Setup, SPOT, SURVEY, VISIT, words } from '../../../tests/survey-world'

const button = (name: string) => screen.getByRole('button', { name })
const [MOOD, NOTE] = SURVEY.questions as [Survey['questions'][number], Survey['questions'][number]]
const AGE = { ...NOTE, key: 'age', label: { de: 'Alter' }, about_person: true }
const HOME = { ...NOTE, key: 'home', label: { de: 'Wohnort' }, about_person: true }
const survey = { questions: [MOOD, NOTE, AGE, HOME] }
const shown = [
  { question: 'note', required: false },
  { question: 'age', required: true },
  { question: 'home', required: false },
]

type App = ReturnType<typeof open>

/** Taps a spot, confirms it and waits for the questions. */
async function choose(app: App) {
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await screen.findByRole('dialog', { name: words.mySpot })
}

async function answering(setup: Setup = {}) {
  const app = open({ survey, visit: { shown }, ...setup })
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  await choose(app)
  return app
}

const asksAboutPerson = () => screen.queryByRole('textbox', { name: /Alter/ }) !== null
const sent = (app: App) =>
  app.asked.filter(({ method }) => method === 'PUT').map(({ body }) => (body as NewSubmission).answers)

async function firstSpot(setup: Setup = {}) {
  const app = await answering(setup)
  await app.user.type(screen.getByRole('textbox', { name: /Alter/ }), '34')
  await app.user.click(button(words.save))
  return app
}

it('[A18] asks about the person once, and sends the answers again with every further spot', async () => {
  const app = await firstSpot()
  await app.user.click(await screen.findByRole('button', { name: words.another }))
  await choose(app)
  expect(asksAboutPerson()).toBe(false)
  expect(screen.queryByText(words.aboutYou)).toBeNull()
  await app.user.type(screen.getByRole('textbox', { name: 'Bemerkung' }), 'Heiss')
  await app.user.click(button(words.save))
  await screen.findByRole('dialog', { name: words.thanks })
  const about = [
    { question: 'age', state: 'answered', value: '34' },
    { question: 'home', state: 'skipped', value: null },
  ]
  expect(sent(app)).toEqual([
    [{ question: 'note', state: 'skipped', value: null }, ...about],
    [{ question: 'note', state: 'answered', value: 'Heiss' }, ...about],
  ])
})

it('says once where the questions about the person begin', async () => {
  await answering()
  expect(screen.getAllByRole('heading', { name: words.aboutYou })).toHaveLength(1)
  expect(screen.getByText(words.aboutYouText)).toBeVisible()
  const [note, heading, age] = [/Bemerkung/, words.aboutYou, /Alter/].map((text) => screen.getByText(text))
  expect(note?.compareDocumentPosition(heading as Node)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  expect(heading?.compareDocumentPosition(age as Node)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
})

it('counts only the questions that are left', async () => {
  const app = await answering({ visit: { shown, display: 'step' } })
  expect(screen.getByText('Frage 1 von 3')).toBeInTheDocument()
  await app.user.click(button(words.next))
  await app.user.type(screen.getByRole('textbox'), '34')
  await app.user.click(button(words.next))
  await app.user.click(button(words.save))
  await app.user.click(await screen.findByRole('button', { name: words.another }))
  await choose(app)
  expect(screen.getByText('Frage 1 von 1')).toBeInTheDocument()
})

it('[A18] asks about the person again after an answer was refused', async () => {
  const app = await firstSpot({ replies: { 'PUT /submissions/.*': 422 } })
  await screen.findByText(words.refused)
  await choose(app)
  expect(asksAboutPerson()).toBe(true)
})

/** Takes back the own answer that was sent at this place in the order. */
async function takeBack(app: App, index: number) {
  const path = app.asked.filter(({ method }) => method === 'PUT')[index]?.path
  app.tap('onMarker', path?.split('/').at(-1))
  await app.user.click(button(words.takeBack))
  await app.user.click(inFront(words.takeBack))
  await screen.findByText(words.takenBack)
}

it('[A18] forgets the person only with the last answer that is taken back', async () => {
  const app = await firstSpot()
  await app.user.click(await screen.findByRole('button', { name: words.another }))
  await choose(app)
  await app.user.click(button(words.save))
  await app.user.click(await screen.findByRole('button', { name: words.done }))
  await takeBack(app, 0)
  await choose(app)
  expect(asksAboutPerson()).toBe(false)
  await app.user.click(button(words.close))
  await takeBack(app, 1)
  await choose(app)
  expect(asksAboutPerson()).toBe(true)
})

it('[A18] keeps apart what was said in different visits', async () => {
  const app = await firstSpot()
  await app.user.click(await screen.findByRole('button', { name: words.done }))
  // An answer from another day, which this device still knows.
  const [last] = app.device.read('sent') as Sent[]
  app.device.write('sent', [{ ...last, id: 'old', body: { ...last?.body, visit: 'visit-0' } }, last])
  app.view.unmount()
  app.show()
  await screen.findByRole('button', { name: words.add })
  await takeBack(app, 0)
  await choose(app)
  expect(asksAboutPerson()).toBe(true)
})

it('[A18] asks everybody anew who begins a new visit', async () => {
  let begun = 0
  const app = await firstSpot({
    replies: { 'POST /visits': () => ({ ...VISIT, shown, id: `visit-${++begun}` }) },
  })
  app.view.unmount()
  app.show({ survey: 'heat', station: 'roof', kiosk: false })
  await app.user.click(await screen.findByRole('button', { name: words.add }))
  await choose(app)
  expect(asksAboutPerson()).toBe(true)
})
