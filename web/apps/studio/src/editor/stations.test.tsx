import type { Station, SurveyDocument } from '@wellspace/api'
import type { Position, View, ViewerEvents } from '@wellspace/viewer'
import { act, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { nth } from '../../../../tests/in-front'
import { later } from '../../../../tests/later'
import { openStudio, PLACE, SURVEY } from '../../../../tests/studio-world'
import { newStation, newSurvey } from './document'

const button = (name: string) => screen.getByRole('button', { name })
const SPOT: Position = { e: 2_681_250.4, n: 1_249_250.6, h: 402 }
const VIEW: View = { target: SPOT, distance: 50, bearing: 90 }

/** The 3D view, seen from the studio. */
const heard: { events?: ViewerEvents } = vi.hoisted(() => ({}))
const viewer = vi.hoisted(() => ({
  ...{
    load: vi.fn(),
    show: vi.fn(),
    view: vi.fn(),
    setDraft: vi.fn(),
    setFloor: vi.fn(),
    setPlacing: vi.fn(),
    dispose: vi.fn(),
  },
}))
vi.mock('@wellspace/viewer', () => ({
  createViewer: (_: unknown, events: ViewerEvents) => {
    heard.events = events
    return viewer
  },
}))
const tap = (spot: Position) => {
  act(() => heard.events?.onPlace?.(spot))
}

beforeEach(() => {
  vi.clearAllMocks()
  viewer.load.mockResolvedValue({})
  viewer.view.mockReturnValue(VIEW)
})

const EMPTY: SurveyDocument = { ...newSurvey('Hitze'), place: 'place-1' }
const STATION: Station = { ...newStation(EMPTY, 'Brunnen'), position: SPOT, view: { ...VIEW, bearing: 10 } }

async function stations(document: SurveyDocument) {
  let current = { ...SURVEY, document }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) => (current = { ...current, ...(body as object), revision: 4 }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: 'Stations' }))
  return {
    ...studio,
    saved: async () => {
      await studio.user.click(button('Save'))
      await screen.findByText('Everything is saved.')
      return current.document.stations
    },
  }
}

it('[V7] a new station gets a spot and the view that is seen while choosing it', async () => {
  const { user, saved } = await stations(EMPTY)
  await user.type(screen.getByLabelText('Name of a new station'), 'Brunnen{Enter}')
  await waitFor(() => {
    expect(button('Set the position')).toBeEnabled()
  })
  await user.click(button('Set the position'))
  expect(viewer.load).toHaveBeenCalledWith('/places/v1/place.json')
  expect(viewer.show).not.toHaveBeenCalled()
  // This place has no floors.
  expect(viewer.setFloor).toHaveBeenLastCalledWith(null)
  expect(screen.queryByRole('group', { name: 'Floor' })).toBeNull()
  expect(button('Use this spot and view')).toBeDisabled()
  tap(SPOT)
  expect(viewer.setDraft).toHaveBeenLastCalledWith(SPOT)
  await user.click(button('Use this spot and view'))
  expect(button('Move the station')).toBeVisible()
  expect(viewer.dispose).toHaveBeenCalledOnce()
  expect(await saved()).toMatchObject([
    { key: 'brunnen', name: { de: 'Brunnen' }, position: SPOT, view: VIEW },
  ])
})

it('[V7] moving a station starts from the view it has', async () => {
  const { user } = await stations({ ...EMPTY, stations: [STATION] })
  await user.click(await screen.findByRole('button', { name: 'Move the station' }))
  await waitFor(() => {
    expect(viewer.show).toHaveBeenCalledWith(STATION.view)
  })
  await user.click(button('Close'))
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V7] no view can be chosen before there is one', async () => {
  const loading = later()
  viewer.load.mockReturnValue(loading.promise)
  const { user } = await stations({ ...EMPTY, stations: [STATION] })
  await user.click(await screen.findByRole('button', { name: 'Move the station' }))
  expect(button('Use this spot and view')).toBeDisabled()
  await user.click(button('Close'))
  loading.resolve({})
  await loading.promise
  expect(viewer.show).not.toHaveBeenCalled()
})

it('[V3] says that the place could not be loaded', async () => {
  viewer.load.mockRejectedValue(new Error('gone'))
  const { user } = await stations({ ...EMPTY, stations: [STATION] })
  await user.click(await screen.findByRole('button', { name: 'Move the station' }))
  expect(await screen.findByText('The place could not be loaded.')).toBeVisible()
})

it('needs a place before a station can have a spot', async () => {
  const unnamed = EMPTY.questionnaires.map((entry) => ({ ...entry, name: '' }))
  await stations({ ...EMPTY, place: null, stations: [newStation(EMPTY, 'Brunnen')], questionnaires: unnamed })
  expect(screen.getByRole('option', { name: 'main' })).toBeInTheDocument()
  expect(button('Set the position')).toBeDisabled()
  expect(screen.getByText('Choose a place under “Place and display” first.')).toBeVisible()
})

it('offers only places that are ready and in use', async () => {
  const [ready] = PLACE.versions
  const unfinished = { ...nth(PLACE.versions, 0), id: 'v2', number: 2, state: 'working' as const, url: null }
  const places = [
    { ...PLACE, versions: [ready, unfinished] },
    { ...PLACE, id: 'p2', name: 'Alt', retired: true },
    { ...PLACE, id: 'p3', name: 'Neu', versions: [unfinished] },
  ]
  const { user } = openStudio('/projects/p1/surveys/s1/edit', { 'GET /places': () => places })
  await user.click(await screen.findByRole('radio', { name: 'Place and display' }))
  expect(await screen.findByRole('option', { name: 'Turbinenplatz' })).toBeInTheDocument()
  for (const name of ['Alt', 'Neu']) expect(screen.queryByRole('option', { name })).toBeNull()
})

it('edits stations in a table, one line for each', async () => {
  const { user, saved } = await stations({ ...EMPTY, stations: [STATION, newStation(EMPTY, 'Bank')] })
  expect(screen.getAllByRole('columnheader').map((head) => head.textContent)).toEqual([
    ...['Name', 'Position', 'Questionnaire', 'State'],
  ])
  const all = screen.getByRole('region', { name: 'Stations' })
  const lines = within(all).getAllByRole('row')
  const [fountain, bench] = [within(nth(lines, 1)), within(nth(lines, 2))]
  await user.type(fountain.getByLabelText('Name (de)'), ' 1')
  await user.selectOptions(fountain.getByLabelText('Questionnaire'), 'main')
  expect(fountain.getByLabelText('Questionnaire')).toHaveValue('main')
  expect(fountain.getByRole('switch', { name: 'In use' })).toBeChecked()
  await user.click(fountain.getByRole('switch', { name: 'In use' }))
  expect(bench.getByRole('switch', { name: 'In use' })).toBeChecked()
  expect(await saved()).toMatchObject([
    { key: 'brunnen', name: { de: 'Brunnen 1' }, questionnaire: 'main', retired: true },
    { key: 'bank', questionnaire: null, retired: false },
  ])
  await user.click(fountain.getByRole('switch', { name: 'In use' }))
  await user.selectOptions(fountain.getByLabelText('Questionnaire'), 'Default questionnaire')
  await user.click(button('Delete the station Bank'))
  expect(await saved()).toMatchObject([{ key: 'brunnen', questionnaire: null, retired: false }])
})

it('has no table before there is a station', async () => {
  await stations(EMPTY)
  expect(screen.getByLabelText('Name of a new station')).toBeVisible()
  expect(screen.queryByRole('region', { name: 'Stations' })).toBeNull()
  expect(screen.queryByText('Choose a place under “Place and display” first.')).toBeNull()
})

it('leads to the links and codes', async () => {
  const { user } = await stations({ ...EMPTY, stations: [STATION] })
  await user.click(screen.getByRole('link', { name: 'Links and QR codes' }))
  expect(await screen.findByText('Print the chosen ones')).toBeVisible()
})
