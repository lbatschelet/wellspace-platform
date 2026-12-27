import type { StudioPlace } from '@wellspace/api'
import { screen, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { nth } from '../../../../tests/in-front'
import type { Reply } from '../../../../tests/server'
import { AS_REVIEWER, openStudio, PLACE, refusal, SURVEY } from '../../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const PAGE = '/projects/p1/places'
const OLD: StudioPlace = { ...PLACE, id: 'place-0', name: 'Limmatplatz', retired: true }

const viewer = vi.hoisted(() => ({ load: vi.fn(), setPlacing: vi.fn(), dispose: vi.fn() }))
vi.mock('@wellspace/viewer', () => ({ createViewer: () => viewer }))

beforeEach(() => {
  vi.clearAllMocks()
  viewer.load.mockResolvedValue({})
})

/** A server that keeps what a place is called and whether it is retired. */
async function places(start: StudioPlace[], more: Record<string, Reply> = {}) {
  let all = start
  const studio = openStudio(PAGE, {
    'GET /places': () => all,
    'PUT /places/place-1': ({ body }) => {
      all = all.map((place) => (place.id === 'place-1' ? { ...place, ...(body as object) } : place))
      return nth(all, 0)
    },
    ...more,
  })
  await screen.findByRole('heading', { name: 'Turbinenplatz' })
  return studio
}
const headings = () => screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)

it('[V16] shows a place in 3D, in the version that was asked for', async () => {
  const first = nth(PLACE.versions, 0)
  const second = { ...first, id: 'v2', number: 2, url: '/places/v2/place.json' }
  const third = { ...first, id: 'v3', number: 3, state: 'working' as const, url: null }
  const { user } = await places([{ ...PLACE, versions: [first, second, third] }])
  expect(screen.getAllByRole('button', { name: /^Look at version/ })).toHaveLength(2)
  await user.click(button('Look at version 2'))
  const dialog = within(screen.getByRole('dialog', { name: 'Turbinenplatz' }))
  expect(dialog.getByRole('application', { name: 'Place' })).toBeVisible()
  expect(viewer.load).toHaveBeenCalledExactlyOnceWith('/places/v2/place.json')
  // Nobody chooses a spot here.
  expect(viewer.setPlacing).toHaveBeenCalledExactlyOnceWith(false)
  expect(screen.queryByText('The place could not be loaded.')).toBeNull()
  await user.click(dialog.getByRole('button', { name: 'Close' }))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(viewer.dispose).toHaveBeenCalledOnce()
})

it('[V3] says that a place cannot be shown', async () => {
  viewer.load.mockRejectedValue(new Error('gone'))
  const { user } = await places([PLACE])
  await user.click(button('Look at version 1'))
  expect(await screen.findByText('The place could not be loaded.')).toBeVisible()
})

it('[V16] renames a place', async () => {
  const { user, changes } = await places([PLACE])
  await user.click(button('Rename'))
  const dialog = within(screen.getByRole('dialog', { name: 'Rename Turbinenplatz' }))
  await user.type(dialog.getByLabelText('New name'), ' West{Enter}')
  expect(await screen.findByRole('heading', { name: 'Turbinenplatz West' })).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(changes()).toEqual([
    ['PUT /projects/p1/places/place-1', { name: 'Turbinenplatz West', retired: false }],
  ])
})

it('[V3] keeps the new name if it could not be saved', async () => {
  const { user } = await places([PLACE], { 'PUT /places/place-1': refusal('Not today.') })
  await user.click(button('Rename'))
  await user.type(screen.getByLabelText('New name'), ' West{Enter}')
  const dialog = within(screen.getByRole('dialog'))
  expect(await dialog.findByText('Not today.')).toBeVisible()
  expect(dialog.getByLabelText('New name')).toHaveValue('Turbinenplatz West')
  await user.click(dialog.getByRole('button', { name: 'Close' }))
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V16] retires a place and takes it back', async () => {
  const { user, changes } = await places([PLACE, { ...PLACE, id: 'place-2', name: 'Escher-Wyss-Platz' }])
  expect(headings()).toEqual(['Turbinenplatz', 'Escher-Wyss-Platz', 'New place'])
  expect(screen.queryByText('Retired')).toBeNull()
  expect(screen.queryByText(/^Surveys that use this place/)).toBeNull()
  await user.click(nth(screen.getAllByRole('button', { name: 'Retire' }), 0))
  expect(await screen.findByText('Retired')).toBeVisible()
  // What is retired stands below, and gets no new version.
  expect(headings()).toEqual(['Escher-Wyss-Platz', 'Turbinenplatz', 'New place'])
  expect(screen.getAllByRole('button', { name: 'New version' })).toHaveLength(1)
  expect(screen.getByText(/^Surveys that use this place keep it/)).toBeVisible()
  await user.click(button('Use it again'))
  expect(await screen.findAllByRole('button', { name: 'Retire' })).toHaveLength(2)
  expect(changes().map(([, body]) => body)).toEqual([
    { name: 'Turbinenplatz', retired: true },
    { name: 'Turbinenplatz', retired: false },
  ])
})

it('closes the import when a place is retired', async () => {
  const { user } = await places([{ ...PLACE, versions: [] }])
  expect(screen.getByRole('radio', { name: 'Official 3D map' })).toBeVisible()
  await user.click(button('Retire'))
  expect(await screen.findByText('Retired')).toBeVisible()
  expect(screen.queryByRole('radio', { name: 'Official 3D map' })).toBeNull()
})

it('[V2] lets reviewers look at places and change none', async () => {
  await places([PLACE], AS_REVIEWER)
  expect(button('Look at version 1')).toBeVisible()
  for (const name of ['Rename', 'Retire', 'New version'])
    expect(screen.queryByRole('button', { name })).toBeNull()
})

it('[V16] keeps a retired place in the survey that uses it, and offers no other', async () => {
  const document = { ...SURVEY.document, place: OLD.id }
  const { user } = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
    'GET /places': () => [PLACE, OLD, { ...OLD, id: 'place-3', name: 'Bellevue' }],
  })
  await user.click(await screen.findByRole('radio', { name: 'Place and display' }))
  const choice = await screen.findByRole('option', { name: 'Limmatplatz' })
  expect(screen.getByLabelText('Where people leave their answers')).toHaveValue(OLD.id)
  expect(choice).toBeInTheDocument()
  expect(screen.queryByRole('option', { name: 'Bellevue' })).toBeNull()
})
