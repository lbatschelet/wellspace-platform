import type { NewSubmission, OthersAnswer, Survey } from '@wellspace/api'
import type { Marker } from '@wellspace/viewer'
import { screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { later } from '../../../tests/later'
import { answering, open, type Setup, SPOT, SURVEY, VISIT, words } from '../../../tests/survey-world'
import { startFloor } from './floors'

// The simulated browser cannot scroll.
Element.prototype.scrollIntoView = () => undefined

const floor = (key: string, name: string, lowest: number) => ({
  ...{ key, lowest, highest: lowest + 2.5 },
  name: { de: name, en: `${name} in English` },
})
const GROUND = floor('ground', 'Erdgeschoss', 402)
const UPPER = floor('upper', '1. Stock', 405)
const CELLAR = floor('cellar', 'Keller', 399)
const FLOORS = [GROUND, UPPER, CELLAR]
const inHouse = (setup: Setup = {}): Setup => ({ ...setup, survey: { floors: FLOORS, ...setup.survey } })

/** The station of somebody else, in the cellar. */
const ELSEWHERE = { key: 'other', name: {}, position: { ...SPOT, h: 399 }, view: null }

const button = (name: string) => screen.getByRole('button', { name })
const radio = (name: string) => screen.getByRole('radio', { name })
const theirs = (id: string, on: string): OthersAnswer => ({ id, position: SPOT, floor: on, answers: {} })

async function inside(setup: Setup = {}) {
  const app = open(inHouse(setup))
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  const { setMarkers, setFloor, setDraft } = app.viewer.told
  return {
    ...app,
    opened: () => setFloor.mock.lastCall?.[0] as unknown,
    markers: () => (setMarkers.mock.lastCall?.[0] as Marker[]).map(({ id }) => id),
    draft: () => setDraft.mock.lastCall?.[0] as unknown,
    sent: () =>
      app.asked.filter(({ method }) => method === 'PUT').map(({ body }) => (body as NewSubmission).floor),
  }
}

it('[U11] opens the first floor, and another one if somebody wants to see it', async () => {
  const app = await inside()
  const floors = within(screen.getByRole('group', { name: words.floors })).getAllByRole('radio')
  expect(floors.map((input) => input.closest('label')?.textContent)).toEqual([
    '1. Stock',
    'Erdgeschoss',
    'Keller',
  ])
  expect(radio('Erdgeschoss')).toBeChecked()
  expect(app.opened()).toMatchObject({ lowest: 402, highest: 404.5 })
  await app.user.click(radio('1. Stock'))
  expect(radio('1. Stock')).toBeChecked()
  expect(app.opened()).toMatchObject({ lowest: 405, highest: 407.5 })
  await app.user.selectOptions(screen.getByRole('combobox', { name: words.language }), 'en')
  expect(radio('1. Stock in English')).toBeChecked()
})

it('[U11] begins on the floor of the station', () => {
  const at = (h: number | null, floors = FLOORS) => {
    const position = h === null ? null : { ...SPOT, h }
    const survey = {
      ...SURVEY,
      floors,
      stations: [ELSEWHERE, { key: 'bench', name: {}, position, view: null }],
    }
    return startFloor(survey, 'bench')?.key
  }
  expect([404.4, 404.5, 404.6, 405, 399].map((h) => at(h))).toEqual([
    'ground',
    'upper',
    'upper',
    'upper',
    'cellar',
  ])
  expect([at(398.4), at(500), at(null)]).toEqual(['ground', 'ground', 'ground'])
  expect(startFloor({ ...SURVEY, floors: FLOORS }, null)).toBe(GROUND)
  expect(at(402, [])).toBeUndefined()
})

it('[U11] shows only the markers of the open floor, and on all floors those of one that is gone', async () => {
  const others = [theirs('low', 'ground'), theirs('high', 'upper'), theirs('lost', 'attic')]
  const app = await inside({ survey: { others_shown: true }, others })
  expect(app.markers()).toEqual(['low', 'lost'])
  await app.user.click(radio('1. Stock'))
  expect(app.markers()).toEqual(['high', 'lost'])
})

it('[U11] sends an answer to the floor its spot was chosen on', async () => {
  const visit = later()
  const app = await inside({ replies: { 'POST /visits': () => visit.promise } })
  await app.user.click(radio('1. Stock'))
  await app.user.click(button(words.add))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  // Somebody looks around while the questions are on their way.
  await app.user.click(radio('Keller'))
  visit.resolve({ ...VISIT, shown: [{ question: 'mood', required: false }] })
  await screen.findByRole('dialog', { name: words.mySpot })
  expect(app.asked.find(({ path }) => path.endsWith('/visits'))?.body).toMatchObject({ consent: false })
  await app.user.click(button(words.save))
  await waitFor(() => {
    expect(app.sent()).toEqual(['upper'])
  })
  expect(app.markers()).toEqual([])
  await app.user.click(await screen.findByRole('button', { name: words.done }))
  await app.user.click(radio('1. Stock'))
  expect(app.markers()).toHaveLength(1)
})

it('[U11] asks for the spot again if another floor is opened', async () => {
  const app = await inside()
  await app.user.click(button(words.add))
  await app.user.click(radio('1. Stock'))
  expect(screen.getByRole('heading', { name: words.chooseSpot })).toBeVisible()
  app.tap('onPlace', SPOT)
  expect(app.draft()).toEqual(SPOT)
  await app.user.click(radio('Keller'))
  expect(screen.getByRole('heading', { name: words.chooseSpot })).toBeVisible()
  expect(app.draft()).toBeNull()
})

it('[U11] points at spots on several floors, and shows only those of the open one', async () => {
  const hottest: Survey['questions'][number] = {
    ...{ key: 'hottest', type: 'spots', label: { de: 'Wo?' }, help: {} },
    ...{ about_person: false, retired: false, most: 3, reasons: false, max_length: 500 },
  }
  const app = await inside({
    survey: { questions: [...SURVEY.questions, hottest] },
    visit: { shown: [{ question: 'hottest', required: true }] },
  })
  await app.user.click(button(words.add))
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await app.user.click(await screen.findByRole('button', { name: words.spotsPoint }))
  expect(app.markers()).toEqual(['marker'])
  app.tap('onPlace', SPOT)
  await app.user.click(radio('1. Stock'))
  expect(app.markers()).toEqual([])
  // The spot was on the other one.
  expect(app.draft()).toBeNull()
  app.tap('onPlace', { ...SPOT, h: 405 })
  await app.user.click(button(words.confirm))
  await app.user.click(button(words.spotsAnother))
  expect(app.markers()).toEqual(['spot-0'])
  await app.user.click(radio('Erdgeschoss'))
  expect(app.markers()).toEqual(['marker'])
})

it('has nothing to choose with a single floor, and none without', async () => {
  const two = await inside({ survey: { floors: [UPPER, GROUND] } })
  expect(screen.getByRole('group', { name: words.floors })).toBeVisible()
  two.view.unmount()
  const one = await inside({ survey: { floors: [UPPER] } })
  expect(screen.queryByRole('group', { name: words.floors })).toBeNull()
  expect(one.opened()).toMatchObject({ lowest: 405 })
  one.view.unmount()
  const none = await answering()
  expect(screen.queryByRole('group', { name: words.floors })).toBeNull()
  expect(none.viewer.told.setFloor).toHaveBeenLastCalledWith(null)
})
