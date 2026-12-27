import type { Floor, Station, SurveyDocument } from '@wellspace/api'
import type { Position, View, ViewerEvents } from '@wellspace/viewer'
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { openStudio, SURVEY } from '../../../../tests/studio-world'
import { newStation, newSurvey } from './document'

const button = (name: string) => screen.getByRole('button', { name })

/** The 3D view, seen from the studio. */
const heard: { events?: ViewerEvents; element?: Element } = vi.hoisted(() => ({}))
const viewer = vi.hoisted(() => ({
  ...{ load: vi.fn(), show: vi.fn(), view: vi.fn(), setDraft: vi.fn() },
  ...{ setFloor: vi.fn(), setPlacing: vi.fn(), dispose: vi.fn() },
}))
vi.mock('@wellspace/viewer', () => ({
  createViewer: (element: Element, events: ViewerEvents) => {
    heard.element = element
    heard.events = events
    return viewer
  },
}))
const tap = (spot: Position) => {
  act(() => heard.events?.onPlace?.(spot))
}

const VIEW: View = { target: { e: 2_681_250, n: 1_249_250, h: 402 }, distance: 50, bearing: 90 }
/** A building from 399.96 to 412.34 metres. */
const EXTENT = {
  min: { e: 2_681_200, n: 1_249_200, h: 399.96 },
  max: { e: 2_681_300, n: 1_249_300, h: 412.34 },
}

beforeEach(() => {
  vi.clearAllMocks()
  viewer.load.mockResolvedValue({ extent: EXTENT })
  viewer.view.mockReturnValue(VIEW)
})

const EMPTY: SurveyDocument = { ...newSurvey('Hitze'), place: 'place-1' }
const GROUND: Floor = { key: 'eg', name: { de: 'EG' }, lowest: 400, highest: 402.8 }
const UPPER: Floor = { key: '1-og', name: { de: '1. OG' }, lowest: 403, highest: 406 }

async function survey(document: SurveyDocument, section: 'Place and display' | 'Stations') {
  let current = { ...SURVEY, document }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) => (current = { ...current, ...(body as object), revision: 4 }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: section }))
  return {
    ...studio,
    saved: async () => {
      await studio.user.click(button('Save'))
      await screen.findByText('Everything is saved.')
      return current.document
    },
  }
}

it('[V13] names a floor and measures it in the place, which shows it as it will look', async () => {
  const { user, saved } = await survey(EMPTY, 'Place and display')
  await user.type(screen.getByLabelText('Name of a new floor'), 'EG{Enter}')
  expect(screen.getByText('No heights yet')).toBeVisible()
  await waitFor(() => {
    expect(button('Set the heights of EG')).toBeEnabled()
  })
  await user.click(button('Set the heights of EG'))
  const dialog = within(screen.getByRole('dialog'))
  expect(dialog.getByRole('heading', { name: 'EG' })).toBeVisible()
  expect(viewer.load).toHaveBeenCalledWith('/places/v1/place.json')
  const cut = await dialog.findByRole('slider', { name: 'Cut open' })
  expect(heard.element).toBe(dialog.getByRole('application', { name: 'Place' }))
  expect(viewer.setPlacing).toHaveBeenCalledWith(true)
  // It begins with the whole building.
  expect(viewer.setFloor).toHaveBeenLastCalledWith({ lowest: 400, highest: 412.3 })
  expect([cut.getAttribute('min'), cut.getAttribute('max')]).toEqual(['399', '413'])
  expect(dialog.getByText('399 m')).toBeInTheDocument()
  expect(dialog.getByText('413 m')).toBeInTheDocument()
  fireEvent.change(cut, { target: { value: '402.8' } })
  expect(viewer.setFloor).toHaveBeenLastCalledWith({ lowest: 400, highest: 402.8 })
  tap({ e: 2_681_250, n: 1_249_250, h: 400.14 })
  expect(viewer.setFloor).toHaveBeenLastCalledWith({ lowest: 400.1, highest: 402.8 })
  await user.click(button('Use these heights'))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(viewer.dispose).toHaveBeenCalledOnce()
  expect(screen.getByText('400.1 to 402.8 m above sea level')).toBeVisible()
  expect((await saved()).floors).toEqual([{ key: 'eg', name: { de: 'EG' }, lowest: 400.1, highest: 402.8 }])
})

it('[V13] takes heights that are known, and refuses a floor that ends below its beginning', async () => {
  const { user, saved } = await survey({ ...EMPTY, floors: [GROUND, UPPER] }, 'Place and display')
  await waitFor(() => {
    expect(button('Set the heights of 1. OG')).toBeEnabled()
  })
  await user.click(button('Set the heights of 1. OG'))
  expect(screen.queryByText('The place could not be loaded.')).toBeNull()
  const lowest = await screen.findByLabelText('Floor, metres above sea level')
  const highest = screen.getByLabelText('Cut open at, metres above sea level')
  expect(viewer.setFloor).toHaveBeenLastCalledWith({ lowest: 403, highest: 406 })
  fireEvent.change(lowest, { target: { value: '406' } })
  expect(button('Use these heights')).toBeDisabled()
  fireEvent.change(highest, { target: { value: '406.5' } })
  await user.click(button('Use these heights'))
  expect((await saved()).floors).toEqual([GROUND, { ...UPPER, lowest: 406, highest: 406.5 }])
})

it('keeps the heights if the dialog is closed, and says if there is no place to measure in', async () => {
  viewer.load.mockRejectedValue(new Error('gone'))
  const { user } = await survey({ ...EMPTY, floors: [GROUND] }, 'Place and display')
  await waitFor(() => {
    expect(button('Set the heights of EG')).toBeEnabled()
  })
  await user.click(button('Set the heights of EG'))
  expect(await screen.findByText('The place could not be loaded.')).toBeVisible()
  expect(screen.queryByRole('slider')).toBeNull()
  await user.click(button('Close'))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByText('400 to 402.8 m above sea level')).toBeVisible()
})

it('renames, sorts and removes floors, and measures none without a place', async () => {
  const roof: Floor = { ...UPPER, key: 'dach', name: {} }
  const { user, saved } = await survey(
    { ...EMPTY, place: null, floors: [GROUND, UPPER, roof] },
    'Place and display',
  )
  expect(button('Set the heights of EG')).toBeDisabled()
  await user.type(screen.getByLabelText('Name of floor “eg” (de)'), ' Nord')
  button('Move EG Nord, 1 of 3').focus()
  await user.keyboard('{ArrowDown}')
  await user.click(button('Remove dach'))
  expect((await saved()).floors).toEqual([UPPER, { ...GROUND, name: { de: 'EG Nord' } }])
})

const SPOT: Position = { e: 2_681_250, n: 1_249_250, h: 403.2 }

it('[V13] puts a station on a floor, which is open while one looks for the spot', async () => {
  const document = { ...EMPTY, floors: [GROUND, UPPER], stations: [newStation(EMPTY, 'Brunnen')] }
  const { user, saved } = await survey(document, 'Stations')
  await waitFor(() => {
    expect(button('Set the position')).toBeEnabled()
  })
  await user.click(button('Set the position'))
  await waitFor(() => {
    expect(viewer.setFloor).toHaveBeenLastCalledWith(GROUND)
  })
  // The top one first, as in a lift.
  expect(
    screen.getAllByRole('radio', { name: /EG|OG/ }).map((radio) => radio.parentElement?.textContent),
  ).toEqual(['1. OG', 'EG'])
  tap({ ...SPOT, h: 400 })
  expect(button('Use this spot and view')).toBeEnabled()
  await user.click(screen.getByRole('radio', { name: '1. OG' }))
  expect(viewer.setFloor).toHaveBeenLastCalledWith(UPPER)
  // The spot was on the other one.
  expect(viewer.setDraft).toHaveBeenLastCalledWith(null)
  expect(button('Use this spot and view')).toBeDisabled()
  tap(SPOT)
  await user.click(button('Use this spot and view'))
  expect((await saved()).stations).toMatchObject([{ position: SPOT, view: VIEW }])
})

it('[V13] opens the floor on which a station stands', async () => {
  const station: Station = { ...newStation(EMPTY, 'Brunnen'), position: SPOT, view: VIEW }
  const { user } = await survey({ ...EMPTY, floors: [GROUND, UPPER], stations: [station] }, 'Stations')
  await user.click(await screen.findByRole('button', { name: 'Move the station' }))
  expect(screen.getByRole('radio', { name: '1. OG' })).toBeChecked()
  await waitFor(() => {
    expect(viewer.setFloor).toHaveBeenLastCalledWith(UPPER)
  })
  expect(viewer.setDraft).toHaveBeenLastCalledWith(SPOT)
})
