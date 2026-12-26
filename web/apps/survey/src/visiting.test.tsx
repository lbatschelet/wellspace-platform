import type { OthersAnswer } from '@wellspace/api'
import { act, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { inFront } from '../../../tests/in-front'
import { later } from '../../../tests/later'
import { serve } from '../../../tests/server'
import { fakeViewer, open, PLACE, type Setup, SPOT, SURVEY, VISIT, words } from '../../../tests/survey-world'
import { wordsAlone, wordsOf } from './words'

const button = (name: string) => screen.getByRole('button', { name })
/** What the app says while it has no survey. */
const alone = wordsAlone('de')

const theirs: OthersAnswer = { id: 'other-1', position: SPOT, answers: { mood: 100, note: 'Heiss' } }
const mine = {
  id: 'mine-1',
  state: 'saved',
  needsApproval: false,
  body: {
    visit: 'visit-1',
    position: SPOT,
    answers: [{ question: 'note', state: 'answered', value: 'Kühl' }],
  },
}

/** Opens the survey for somebody who has read the info. */
async function inside(setup: Setup = {}) {
  const app = open(setup)
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  return app
}

afterEach(() => {
  vi.unstubAllGlobals()
  document.documentElement.lang = ''
})

it('[U2] says that there is no survey at this address', () => {
  open({ address: null })
  expect(screen.getByText(alone.notFound)).toBeInTheDocument()
})

it.each([
  { reply: new Response('{}', { status: 404 }), title: 'Wellspace', says: alone.notFound },
  {
    reply: Response.json(
      { title: { de: 'Hitze' }, message: { en: 'Over', de: 'Vorbei' }, default_language: 'de' },
      { status: 410 },
    ),
    ...{ title: 'Hitze', says: 'Vorbei' },
  },
])('[U2] says so if the survey is not there or over: $says', async ({ reply, title, says }) => {
  open({ replies: { 'GET /heat': reply } })
  expect(await screen.findByText(says)).toBeInTheDocument()
  expect(screen.getByRole('heading')).toHaveTextContent(title)
})

it('[U2] offers to try again if the survey could not be loaded', async () => {
  const app = open({ replies: { 'GET /heat': null } })
  await screen.findByText(alone.failed)
  serve({ 'GET /heat': () => SURVEY })
  await app.user.click(button(alone.retry))
  expect(await screen.findByRole('dialog', { name: 'Hitze' })).toBeInTheDocument()
})

it('[U2] says so if the place cannot be shown, and lets nobody choose a spot in it', async () => {
  await inside({ place: 'broken' })
  expect(await screen.findByText(words.placeFailed)).toBeInTheDocument()
  expect(button(words.add)).toBeDisabled()
  expect(screen.queryByText(words.guide)).toBeNull()
})

it('[U2] says that a spot lies outside, and lets one choose again', async () => {
  const app = await inside()
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  await app.user.click(button(words.add))
  expect(screen.getByText(words.chooseSpot)).toBeInTheDocument()
  app.tap('onOutside')
  expect(screen.getByText(words.outside)).toBeInTheDocument()
  await app.user.click(button(words.cancel))
  expect(button(words.add)).toBeInTheDocument()
  expect(screen.queryByText(words.outside)).toBeNull()
})

it('[U7] tells somebody new what to do, and how to move around', async () => {
  const app = await inside()
  expect(await screen.findByRole('heading', { name: words.guide })).toBeInTheDocument()
  expect(screen.getByText(words.gesturesTouch)).toBeInTheDocument()
  expect(screen.getByText(words.gesturesMouse)).toBeInTheDocument()
  await app.user.click(button(words.add))
  expect(screen.queryByText(words.guide)).toBeNull()
  expect(screen.getByRole('heading', { name: words.chooseSpot })).toBeInTheDocument()
})

it('explains the colours only while there are any on the map', async () => {
  const empty = await inside()
  await screen.findByText(words.guide)
  expect(screen.queryByText('schlecht')).toBeNull()
  empty.view.unmount()
  const app = await inside({ survey: { others_shown: true }, others: [theirs] })
  await screen.findByText(words.guide)
  expect(screen.getByText('schlecht')).toBeInTheDocument()
  await app.user.click(button(words.add))
  app.tap('onPlace', SPOT)
  expect(screen.queryByText('schlecht')).toBeNull()
})

it('has nothing to explain where no question gives the markers a colour', async () => {
  await inside({ survey: { others_shown: true, marker_question: null }, others: [theirs] })
  await screen.findByText(words.guide)
  expect(screen.queryByText('schlecht')).toBeNull()
})

it('[U4] shows an answer of somebody else to read only', async () => {
  const app = await inside({ survey: { others_shown: true }, others: [theirs] })
  app.tap('onMarker', 'other-1')
  const dialog = screen.getByRole('dialog', { name: words.otherSpot })
  expect(within(dialog).getByText('Heiss')).toBeInTheDocument()
  expect(within(dialog).queryByRole('button', { name: words.takeBack })).toBeNull()
  await app.user.click(within(dialog).getByRole('button', { name: words.close }))
  expect(screen.queryByRole('dialog')).toBeNull()
})

async function readingMine(setup: Setup = {}) {
  const app = await inside(setup)
  app.device.write('sent', [mine])
  app.view.unmount()
  app.show()
  await waitFor(() => {
    expect(app.viewer.told.setMarkers).toHaveBeenLastCalledWith([expect.objectContaining({ id: 'mine-1' })])
  })
  app.tap('onMarker', 'mine-1')
  expect(screen.getByText('Kühl')).toBeInTheDocument()
  expect(screen.queryByText(words.guide)).toBeNull()
  return app
}

it('[U4] takes an own answer back, after asking', async () => {
  const app = await readingMine()
  await app.user.click(button(words.takeBack))
  await app.user.click(inFront(words.cancel))
  expect(app.asked.some(({ method }) => method === 'DELETE')).toBe(false)
  await app.user.click(button(words.takeBack))
  await app.user.click(inFront(words.takeBack))
  expect(await screen.findByText(words.takenBack)).toBeInTheDocument()
  expect(app.asked.at(-1)).toMatchObject({ method: 'DELETE', path: '/api/survey/heat/submissions/mine-1' })
  expect(app.viewer.told.setMarkers).toHaveBeenLastCalledWith([])
})

it('[U4] keeps an own answer if it could not be taken back, and says so', async () => {
  const app = await readingMine({ replies: { 'DELETE /submissions/.*': null } })
  await app.user.click(button(words.takeBack))
  await app.user.click(inFront(words.takeBack))
  expect(await screen.findByText(words.failed)).toBeInTheDocument()
  expect(screen.getByText('Kühl')).toBeInTheDocument()
})

it('[U5] begins a new visit at another station, and only there', async () => {
  const app = open({ address: { station: 'roof' } })
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  app.view.unmount()
  for (const station of ['roof', 'bench', 'bench']) {
    const viewer = fakeViewer(undefined)
    const { unmount } = app.show({ survey: 'heat', station, kiosk: false }, viewer.create)
    await screen.findByRole('button', { name: words.add })
    act(() => viewer.events.onPlace?.(SPOT))
    await app.user.click(button(words.confirm))
    await screen.findByRole('dialog', { name: words.mySpot })
    unmount()
  }
  const begun = app.asked.filter(({ method }) => method === 'POST').map(({ body }) => body)
  expect(begun).toMatchObject([{ station: 'roof' }, { station: 'bench' }])
})

it.each([
  { station: 'roof', view: { target: SPOT, distance: 9, bearing: 90 } },
  { station: 'bench', view: { target: { ...SPOT, h: 410 }, distance: 100, bearing: 0 } },
  { station: 'gate', view: PLACE.start_view },
  { station: null, view: PLACE.start_view },
])('[U6] opens the place at $station, and returns there', async ({ station, view }) => {
  const app = open({ address: { station } })
  await waitFor(() => {
    expect(app.viewer.told.show.mock.calls).toEqual([[view]])
  })
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await app.user.click(button('wellspace zürich'))
  expect(app.viewer.told.show.mock.calls).toEqual([[view], [view]])
})

it('[U6] has nowhere to return to while the place is loading', async () => {
  const app = open({ place: 'broken' })
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await app.user.click(button('wellspace zürich'))
  expect(app.viewer.told.show).not.toHaveBeenCalled()
})

it('[U2] shows how much of the place is loaded, and the controls only after that', async () => {
  const loading = later()
  const app = open()
  app.viewer.told.load.mockReturnValue(loading.promise)
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  const bar = screen.getByRole('progressbar', { name: words.loading })
  expect(bar).toHaveAttribute('aria-valuenow', '0')
  app.tap('onProgress', 0.6)
  expect(bar).toHaveAttribute('aria-valuenow', '60')
  expect(screen.queryByRole('button', { name: words.add })).toBeNull()
  await act(async () => {
    loading.resolve(PLACE)
    await loading.promise
  })
  expect(screen.queryByRole('progressbar')).toBeNull()
  expect(button(words.add)).toBeEnabled()
})

it('forgets a place that finishes loading after one has left', async () => {
  for (const outcome of ['resolve', 'reject'] as const) {
    const app = open()
    const loading = later()
    app.viewer.told.load.mockReturnValue(loading.promise)
    await waitFor(() => {
      expect(app.viewer.told.load).toHaveBeenCalled()
    })
    app.view.unmount()
    loading[outcome](PLACE)
    await Promise.allSettled([loading.promise])
    expect(app.viewer.told.show).not.toHaveBeenCalled()
    expect(app.viewer.told.dispose).toHaveBeenCalledOnce()
  }
})

it('shows one floor of a building with several', async () => {
  const floors = [
    { name: 'EG', from: 0, to: 3 },
    { name: 'OG', from: 3, to: 6 },
  ]
  const app = await inside({ place: { floors } })
  expect(await screen.findByRole('radio', { name: 'OG' })).toBeChecked()
  await app.user.click(screen.getByRole('radio', { name: 'EG' }))
  expect(app.viewer.told.setFloor).toHaveBeenLastCalledWith(0)
})

it('[A3] changes the language of everything, and remembers it', async () => {
  const app = await inside()
  expect(document.documentElement.lang).toBe('de')
  await app.user.click(button(words.info))
  await app.user.click(button(words.start))
  await app.user.selectOptions(screen.getByRole('combobox', { name: words.language }), 'en')
  expect(screen.getByRole('button', { name: wordsOf(SURVEY, 'en').add })).toBeInTheDocument()
  expect(document.title).toBe('Heat')
  expect(app.device.read('language')).toBe('en')
})

it('leaves out what a small survey does not need', async () => {
  await inside({ survey: { languages: ['de'], info: {}, marker_question: null } })
  expect(screen.queryByRole('combobox')).toBeNull()
  expect(screen.queryByText('Stimmung')).toBeNull()
})

it('opens the info only until it has been read', async () => {
  const app = await inside()
  expect(app.device.read('info')).toBe('Worum es geht')
  app.view.unmount()
  app.show()
  await screen.findByRole('button', { name: words.add })
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(VISIT.version).toBe(SURVEY.version)
})

it("[U2] shows the survey also without other people's answers", async () => {
  await inside({ survey: { others_shown: true }, replies: { 'GET /answers': 500 } })
  expect(button(words.add)).toBeInTheDocument()
})
