import type { Survey } from '@wellspace/api'
import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { answering, SPOT, SURVEY, words } from '../../../tests/survey-world'

// The simulated browser cannot scroll.
Element.prototype.scrollIntoView = () => undefined

const HOTTEST: Survey['questions'][number] = {
  ...{ key: 'hottest', type: 'spots', label: { de: 'Wo ist es am heissesten?' }, help: {} },
  ...{ about_person: false, retired: false, most: 2, reasons: true, max_length: 500 },
}
const THERE = { ...SPOT, e: SPOT.e + 5 }
const FURTHER = { ...SPOT, e: SPOT.e + 9 }

const button = (name: string) => screen.getByRole('button', { name })
const question = () => screen.queryByRole('dialog', { name: words.mySpot })
const heading = (name: string) => screen.getByRole('heading', { name })

/** Somebody who is asked to point at a spot, and goes to the map to do so. */
async function pointing() {
  const app = await answering({
    survey: { questions: [...SURVEY.questions, HOTTEST], languages: ['de', 'en'], others_shown: true },
    others: [{ id: 'other-1', position: SPOT, floor: '', answers: { mood: 100 } }],
    visit: { shown: [{ question: 'hottest', required: true }] },
  })
  await app.user.click(button(words.spotsPoint))
  return app
}

it('[U7] steps aside while one points at a spot, and comes back with it', async () => {
  const app = await pointing()
  const { told } = app.viewer
  expect(question()).toBeNull()
  expect(heading('Wo ist es am heissesten?')).toBeInTheDocument()
  expect(screen.getByText(words.chooseSpot)).toHaveProperty('tagName', 'P')
  expect(told.setPlacing).toHaveBeenLastCalledWith(true)
  expect(told.setDraft).toHaveBeenLastCalledWith(null)
  expect(told.focus).toHaveBeenLastCalledWith(SPOT, false)

  app.tap('onPlace', THERE)
  expect(heading(words.confirmTitle)).toBeInTheDocument()
  app.tap('onPlace', FURTHER)
  expect(told.setDraft).toHaveBeenLastCalledWith(FURTHER)
  await app.user.click(button(words.confirm))

  expect(question()).toBeInTheDocument()
  expect(told.setPlacing).toHaveBeenLastCalledWith(false)
  expect(told.setDraft).toHaveBeenLastCalledWith(SPOT)
  await app.user.type(screen.getByRole('textbox'), 'Asphalt')
  await app.user.click(button(words.save))
  await screen.findByText(words.saved)
  expect(app.asked.find(({ method }) => method === 'PUT')?.body).toMatchObject({
    position: SPOT,
    answers: [{ question: 'hottest', state: 'answered', value: [{ ...FURTHER, reason: 'Asphalt' }] }],
  })
})

it('[U7] shows only what one has said oneself while one points', async () => {
  const app = await pointing()
  const { told } = app.viewer
  const mine = { id: 'marker', position: SPOT, color: '#8b8f9c', label: words.mySpot }
  expect(told.setMarkers).toHaveBeenLastCalledWith([mine])
  app.tap('onPlace', THERE)
  await app.user.click(button(words.confirm))
  await waitFor(() => {
    expect(told.setMarkers).toHaveBeenLastCalledWith([expect.objectContaining({ id: 'other-1' })])
  })
  await app.user.click(button(words.spotsAnother))
  expect(told.setMarkers).toHaveBeenLastCalledWith([
    mine,
    { id: 'spot-0', position: { ...THERE, reason: '' }, color: '#1f7a5c', label: 'Stelle 1' },
  ])
})

it('[U3] loses nothing while one points, whatever else one taps', async () => {
  const app = await pointing()
  expect(screen.queryByRole('button', { name: words.info })).toBeNull()
  expect(screen.queryByText('schlecht')).toBeNull()
  app.tap('onMarker', 'other-1')
  expect(screen.queryByRole('dialog')).toBeNull()
  app.tap('onOutside')
  expect(screen.getByText(words.outside)).toBeInTheDocument()
  await app.user.click(button(words.close))
  expect(screen.queryByText(words.outside)).toBeNull()
  expect(heading('Wo ist es am heissesten?')).toBeInTheDocument()
  app.tap('onOutside')
  app.tap('onPlace', THERE)
  expect(screen.queryByText(words.outside)).toBeNull()
  await app.user.click(button(words.cancel))
  expect(question()).toBeInTheDocument()
  expect(button(words.info)).toBeInTheDocument()
  expect(screen.queryByRole('textbox')).toBeNull()
  // It was required, and nobody pointed at anything.
  await app.user.click(button(words.save))
  expect(screen.getByText(words.requiredMissing)).toBeInTheDocument()
})

it('[U4] tells the reasons when one reads the own answer again', async () => {
  const app = await pointing()
  app.tap('onPlace', THERE)
  await app.user.click(button(words.confirm))
  await app.user.type(screen.getByRole('textbox'), 'Asphalt')
  await app.user.click(button(words.save))
  await app.user.click(await screen.findByRole('button', { name: words.done }))
  const [, own] = app.viewer.told.setMarkers.mock.lastCall?.[0] as { id: string }[]
  app.tap('onMarker', own?.id)
  expect(screen.getByText('Stelle 1: Asphalt')).toBeInTheDocument()
})
