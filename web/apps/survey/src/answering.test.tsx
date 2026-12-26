import type { Question } from '@wellspace/api'
import { screen, waitFor, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { inFront } from '../../../tests/in-front'
import { later } from '../../../tests/later'
import { sendForms } from '../../../tests/server'
import { open, type Setup, SPOT, SURVEY, words } from '../../../tests/survey-world'

const WAITING = { others_shown: true, others_need_approval: true }

const button = (name: string) => screen.getByRole('button', { name })
const sent = ({ asked }: ReturnType<typeof open>) => asked.filter(({ method }) => method === 'PUT')

/** Opens the survey, reads the info and taps a spot. */
async function atSpot(setup: Setup = {}) {
  const app = open(setup)
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  await app.user.click(button(words.add))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  return app
}

async function answering(setup: Setup = {}) {
  const app = await atSpot(setup)
  await screen.findByRole('dialog', { name: words.mySpot })
  return app
}

it('[U1] leads from a spot on the map to a saved answer, and says so', async () => {
  const app = await answering()
  const { told } = app.viewer
  expect(told.setPlacing).toHaveBeenCalledWith(true)
  expect(told.setPlacing).toHaveBeenLastCalledWith(false)
  expect(told.setDraft).toHaveBeenLastCalledWith(SPOT)
  await app.user.type(screen.getByRole('textbox'), 'Viel Schatten')
  await app.user.click(button(words.save))
  expect(await screen.findByText(words.saved)).toBeInTheDocument()
  expect(screen.queryByRole('dialog', { name: words.mySpot })).toBeNull()
  expect(sent(app)).toEqual([
    {
      method: 'PUT',
      path: expect.stringMatching(/^\/api\/survey\/heat\/submissions\/[0-9a-f-]{36}$/) as string,
      query: {},
      body: {
        visit: 'visit-1',
        position: SPOT,
        answers: [
          { question: 'mood', state: 'untouched', value: null },
          { question: 'note', state: 'answered', value: 'Viel Schatten' },
        ],
      },
    },
  ])
  expect(told.setMarkers).toHaveBeenLastCalledWith([
    expect.objectContaining({ position: SPOT, label: words.mySpot, waiting: false }),
  ])
  await app.user.click(button(words.done))
  expect(screen.queryByText(words.saved)).toBeNull()
  expect(screen.getByText(words.finished)).toBeInTheDocument()
  await app.user.click(button(words.close))
  expect(screen.queryByText(words.finished)).toBeNull()
})

it('[U7] lets one move the spot, and asks about it only once it is confirmed', async () => {
  const app = open()
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await app.user.click(await screen.findByRole('button', { name: words.add }))
  const { told } = app.viewer
  expect(told.setPlacing).toHaveBeenLastCalledWith(true)
  expect(told.focus).not.toHaveBeenCalled()
  app.tap('onPlace', SPOT)
  expect(screen.getByRole('heading', { name: words.confirmTitle })).toBeInTheDocument()
  expect(screen.getByText(words.confirmText)).toHaveProperty('tagName', 'P')
  expect(told.focus).toHaveBeenLastCalledWith(SPOT, false)
  expect(told.setPlacing).toHaveBeenLastCalledWith(true)
  const moved = { ...SPOT, e: SPOT.e + 5 }
  app.tap('onPlace', moved)
  expect(told.setDraft).toHaveBeenLastCalledWith(moved)
  // The view stays still while one looks for the exact spot.
  expect(told.focus).toHaveBeenCalledOnce()
  expect(app.asked.some(({ method }) => method === 'POST')).toBe(false)
  await app.user.click(button(words.confirm))
  await screen.findByRole('dialog', { name: words.mySpot })
  expect(screen.queryByText(words.guide)).toBeNull()
  expect(told.focus).toHaveBeenLastCalledWith(moved, true)
})

it('[U7] gives up a spot that is not confirmed', async () => {
  const app = open()
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await app.user.click(await screen.findByRole('button', { name: words.add }))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.cancel))
  expect(screen.queryByText(words.confirmTitle)).toBeNull()
  expect(app.viewer.told.focus).toHaveBeenCalledOnce()
  expect(app.viewer.told.setDraft).toHaveBeenLastCalledWith(null)
})

it('[U7] leads from a saved answer to the next spot', async () => {
  const app = await answering()
  await app.user.type(screen.getByRole('textbox'), 'x')
  await app.user.click(button(words.save))
  const dialog = await screen.findByRole('dialog', { name: words.thanks })
  expect(within(dialog).getByText(words.saved)).toBeInTheDocument()
  await app.user.click(button(words.another))
  expect(screen.getByRole('heading', { name: words.chooseSpot })).toBeInTheDocument()
  expect(screen.queryByText(words.saved)).toBeNull()
})

it('[U7] does not interrupt whoever is already busy with the next spot', async () => {
  const saving = later()
  const app = await answering({ replies: { 'PUT /submissions/.*': () => saving.promise } })
  await app.user.type(screen.getByRole('textbox'), 'x')
  await app.user.click(button(words.save))
  await app.user.click(button(words.add))
  saving.resolve({ id: 'x', saved_at: '', waits_for_approval: false })
  expect(await screen.findByText(words.saved)).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('heading', { name: words.chooseSpot })).toBeInTheDocument()
})

it('[U1] says that an answer is checked first if the study wants that', async () => {
  const app = await answering({ survey: WAITING })
  await app.user.type(screen.getByRole('textbox'), 'x')
  await app.user.click(button(words.save))
  expect(await screen.findByText(words.savedWaiting)).toBeInTheDocument()
})

it('[U1] asks for consent before the first answer, and never without it', async () => {
  const app = await atSpot({ survey: { consent: { de: 'Wir speichern [alles](https://x.ch).' } } })
  const dialog = await screen.findByRole('dialog', { name: words.consentTitle })
  expect(screen.queryByText(words.guide)).toBeNull()
  expect(within(dialog).queryByRole('link')).toBeNull()
  expect(app.viewer.told.focus).toHaveBeenLastCalledWith(SPOT, true)
  await app.user.click(button(words.cancel))
  expect(app.asked.some(({ method }) => method === 'POST')).toBe(false)
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await app.user.click(button(words.consentButton))
  await screen.findByRole('dialog', { name: words.mySpot })
  expect(app.asked.at(-1)?.body).toEqual({ language: 'de', consent: true, station: null })
})

it('[U1] asks for no second visit in the same browser tab', async () => {
  const app = await answering()
  await app.user.click(within(screen.getByRole('dialog')).getByRole('button', { name: words.close }))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await screen.findByRole('dialog', { name: words.mySpot })
  expect(app.asked.filter(({ method }) => method === 'POST')).toHaveLength(1)
})

it('[U2] says what to do if the visit could not begin, and lets one try again', async () => {
  const app = await atSpot({ replies: { 'POST /visits': 503 } })
  expect(await screen.findByText(words.failed)).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(app.viewer.told.setDraft).toHaveBeenLastCalledWith(null)
})

it.each([
  { reply: null, says: words.unsent },
  { reply: 422, says: words.refused },
])('[U2] says what became of an answer the server did not take: $says', async ({ reply, says }) => {
  const app = await answering({ replies: { 'PUT /submissions/.*': reply } })
  await app.user.type(screen.getByRole('textbox'), 'x')
  await app.user.click(button(words.save))
  expect(await screen.findByText(says)).toBeInTheDocument()
  expect(screen.queryAllByRole('dialog', { name: words.thanks })).toHaveLength(reply === null ? 1 : 0)
})

it('[U2] asks before it throws away what is written', async () => {
  const app = await answering()
  await app.user.type(screen.getByRole('textbox'), 'Bleibt')
  const close = () =>
    app.user.click(
      within(screen.getByRole('dialog', { name: words.mySpot })).getByRole('button', { name: words.close }),
    )
  await close()
  await app.user.click(inFront(words.keep))
  expect(screen.getByRole('textbox')).toHaveValue('Bleibt')
  await close()
  await app.user.click(inFront(words.discard))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(sent(app)).toEqual([])
})

it('[U3] points out the first missing answer and sends nothing', async () => {
  const scroll = vi.fn()
  Element.prototype.scrollIntoView = scroll
  const app = await answering()
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
  await app.user.click(button(words.save))
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
  expect(scroll.mock.contexts).toEqual([document.getElementById('question-note')])
  expect(sent(app)).toEqual([])
  await app.user.type(screen.getByRole('textbox'), 'x')
  expect(screen.queryByText(words.requiredMissing)).toBeNull()
})

it('[U3] asks one question after the other if the visit wants that', async () => {
  Element.prototype.scrollIntoView = vi.fn()
  const app = await answering({ visit: { display: 'step' } })
  expect(screen.getByText('Frage 1 von 2')).toBeInTheDocument()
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

const VIEW: Question = {
  ...{ key: 'view', type: 'photo', label: { de: 'Was siehst du?' }, help: {}, retired: false },
  about_person: false,
  max_length: 100,
}
const PHOTO = {
  survey: { questions: [...SURVEY.questions, VIEW] },
  visit: { shown: [{ question: 'view', required: true }] },
}

/** The simulated browser can neither read nor draw pictures. */
function pictures(read: () => Promise<unknown>) {
  URL.createObjectURL = () => 'blob:photo'
  URL.revokeObjectURL = () => undefined
  vi.stubGlobal('createImageBitmap', read)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: vi.fn() } as never)
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => {
    done(new Blob(['small'], { type: 'image/jpeg' }))
  })
}

it('[U1] sends a photo first, and then the answer that names it', async () => {
  await sendForms()
  const app = await answering(PHOTO)
  const reading = later()
  pictures(() => reading.promise)
  await app.user.upload(
    screen.getByLabelText(words.photoTake),
    new File(['x'], 'x.jpg', { type: 'image/jpeg' }),
  )
  await app.user.click(button(words.save))
  expect(screen.getAllByText(words.photoReading)).toHaveLength(2)
  reading.resolve({ width: 10, height: 10, close: vi.fn() })
  await screen.findByRole('img', { name: words.photo })
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  const [file, answer] = app.asked.slice(-2)
  expect(file?.method).toBe('POST')
  const number = /^\/api\/survey\/heat\/visits\/visit-1\/questions\/view\/files\/([0-9a-f-]{36})$/.exec(
    file?.path ?? '',
  )?.[1]
  expect(file?.body).toContain('name="file"')
  expect(answer?.body).toMatchObject({
    answers: [{ question: 'view', state: 'answered', value: { photo: number, words: null, lost: false } }],
  })
})

it('[A17] takes no photo on a shared tablet', async () => {
  await answering({ ...PHOTO, address: { kiosk: true } })
  expect(screen.queryByLabelText(words.photoTake)).toBeNull()
  expect(screen.getByRole('textbox', { name: 'Was siehst du?' })).toBeInTheDocument()
})

it('[U1] sends no photo if there is none', async () => {
  const app = await answering({ ...PHOTO, visit: { shown: [{ question: 'view', required: false }] } })
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  expect(app.asked.some(({ path }) => path.includes('/files/'))).toBe(false)
  expect(sent(app)[0]?.body).toMatchObject({
    answers: [{ question: 'view', state: 'skipped', value: null }],
  })
})

it.each([
  [false, 1],
  [true, 0],
])('[A17] lets people leave for another page only on their own device', async (kiosk, links) => {
  open({ survey: { info: { de: 'Mehr auf https://x.ch.' } }, address: { kiosk } })
  await screen.findByRole('button', { name: words.start })
  expect(screen.queryAllByRole('link', { name: 'https://x.ch' })).toHaveLength(links)
})
