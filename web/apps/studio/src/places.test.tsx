import { sendForms } from '../../../tests/server'
import { File } from 'node:buffer'

import type { StudioPlace } from '@wellspace/api'
import { createEvent, fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { nth } from '../../../tests/in-front'
import type { Reply } from '../../../tests/server'
import { AS_REVIEWER, openStudio, PLACE, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const PAGE = '/projects/p1/places'
const VERSION = nth(PLACE.versions, 0)
const NEW: StudioPlace = { ...PLACE, versions: [] }
const IMPORTS = '/projects/p1/places/place-1'

/** The map is 720 by 440 units large; here one unit is half a pixel. */
beforeEach(() => {
  SVGElement.prototype.getBoundingClientRect = () => new DOMRect(10, 20, 360, 220)
  Element.prototype.setPointerCapture = vi.fn()
})

type Pointer = 'pointerDown' | 'pointerMove' | 'pointerUp'

/** The simulated browser knows no positions of pointers, so they are added here. */
function pointer(kind: Pointer, x: number, y: number, on: Element = screen.getByRole('application')) {
  const event = createEvent[kind](on)
  Object.defineProperties(event, { clientX: { value: 10 + x / 2 }, clientY: { value: 20 + y / 2 } })
  fireEvent(on, event)
}
const drag = (from: [number, number], to: [number, number], on?: Element) => {
  pointer('pointerDown', ...from, on)
  pointer('pointerMove', (from[0] + to[0]) / 2, (from[1] + to[1]) / 2)
  pointer('pointerMove', ...to)
  pointer('pointerUp', ...to)
}
const click = (x: number, y: number) => {
  drag([x, y], [x + 2, y])
}
const cornersOf = (sent: unknown) => (sent as { task: { boundary: [number, number][] } }).task.boundary

async function drawing(replies: Record<string, Reply> = {}) {
  const studio = openStudio(PAGE, {
    'GET /places': () => [NEW],
    'POST /imports': () => VERSION,
    ...replies,
  })
  await screen.findByRole('application', { name: 'Map for drawing the area' })
  return studio
}

it('creates a place, and starts with how to fill it', async () => {
  let places: StudioPlace[] = []
  const { user, changes } = openStudio(PAGE, {
    'GET /places': () => places,
    'POST /projects/p1/places': () => {
      places = [NEW]
      return NEW
    },
  })
  expect(await screen.findByText('No places yet')).toBeVisible()
  await user.type(screen.getByLabelText('Name'), 'Turbinenplatz{Enter}')
  expect(await screen.findByRole('radio', { name: 'Official 3D map' })).toBeChecked()
  expect(changes()).toEqual([['POST /projects/p1/places', { name: 'Turbinenplatz' }]])
})

it('[V6] sends the area of the official map as it was drawn', async () => {
  const { user, changes } = await drawing()
  expect(button('Create this place')).toBeDisabled()
  expect(screen.getByText('Click at least three corners.')).toBeVisible()
  click(360, 220)
  click(460, 220)
  click(460, 320)
  click(0, 0)
  await user.click(button('Remove the last corner'))
  // Five metres to a unit: 100 units are 500 metres.
  expect(screen.getByText(/^125.?000 m²$/)).toBeVisible()
  await user.click(button('Create this place'))
  await waitFor(() => {
    expect(changes()).toHaveLength(1)
  })
  const [what, body] = nth(changes(), 0)
  expect(what).toBe(`POST ${IMPORTS}/imports`)
  expect(body).toMatchObject({ task: { kind: 'area', source: 'swisstopo' } })
  const [first, second, third] = cornersOf(body)
  expect(first?.[1]).toBe(second?.[1])
  expect(Number(second?.[0]) - Number(first?.[0])).toBe(500)
  expect(Number(second?.[1]) - Number(third?.[1])).toBe(500)
  await waitFor(() => {
    expect(screen.queryByRole('application')).toBeNull()
  })
})

it('[V6] moves corners and the map apart from each other', async () => {
  const { user, view, changes } = await drawing()
  for (const [x, y] of [
    [100, 100],
    [200, 100],
    [200, 200],
  ] as const)
    click(x, y)
  const corners = () => [...view.container.querySelectorAll('circle')]
  const at = (index: number) => [
    nth(corners(), index).getAttribute('cx'),
    nth(corners(), index).getAttribute('cy'),
  ]
  drag([200, 200], [300, 260], nth(corners(), 2))
  expect(corners()).toHaveLength(3)
  expect([at(0), at(2)]).toEqual([
    ['102', '100'],
    ['300', '260'],
  ])
  // The map: every corner moves with it, and none is added.
  drag([400, 400], [450, 380])
  expect([at(0), at(2)]).toEqual([
    ['152', '80'],
    ['350', '240'],
  ])
  pointer('pointerMove', 10, 10)
  pointer('pointerUp', 10, 10)
  expect(at(0)).toEqual(['152', '80'])
  await user.click(button('Closer'))
  expect(at(0)).not.toEqual(['152', '80'])
  await user.click(button('Farther'))
  expect(at(0)).toEqual(['152', '80'])
  await user.click(button('Create this place'))
  await waitFor(() => {
    expect(changes()).toHaveLength(1)
  })
  const [first, , third] = cornersOf(nth(changes(), 0)[1])
  expect(Number(third?.[0]) - Number(first?.[0])).toBe((300 - 102) * 5)
})

it('zooms only as far as the map goes', async () => {
  const { user, view } = await drawing()
  const picture = () => view.container.querySelector('image')?.getAttribute('href')
  for (let step = 0; step < 14; step++) await user.click(button('Closer'))
  expect(picture()).toContain('/2056/27/')
  for (let step = 0; step < 14; step++) await user.click(button('Farther'))
  expect(picture()).toContain('/2056/15/')
})

it('goes to an address on the map', async () => {
  const result = { id: 1, attrs: { label: '<b>Turbinenplatz</b>', x: 1_249_350, y: 2_681_400 } }
  let results: object[] = []
  const { user, asked, view } = await drawing({ 'GET /SearchServer': () => ({ results }) })
  const search = screen.getByLabelText('Go to an address or a place')
  await user.type(search, 'T{Enter}')
  expect(asked.some(({ path }) => path.endsWith('/SearchServer'))).toBe(false)
  await user.type(search, 'urbinenplatz{Enter}')
  expect(await screen.findByText('Nothing found.')).toBeVisible()
  results = [result]
  await user.type(search, '{Enter}')
  const before = view.container.querySelector('image')?.getAttribute('href')
  await user.click(await screen.findByRole('button', { name: 'Turbinenplatz' }))
  expect(view.container.querySelector('image')?.getAttribute('href')).not.toBe(before)
  expect(screen.queryByRole('button', { name: 'Turbinenplatz' })).toBeNull()
})

it('[V3] says that the search does not answer', async () => {
  const { user } = await drawing({ 'GET /SearchServer': 500 })
  await user.type(screen.getByLabelText('Go to an address or a place'), 'Bern{Enter}')
  expect(await screen.findByText('The search does not answer. Move the map by hand.')).toBeVisible()
})

it('[V6] sends an outline with its credit', async () => {
  const { user, changes } = await drawing({ 'POST /imports': refusal('The outline crosses itself.') })
  await user.click(screen.getByRole('radio', { name: 'Outline only' }))
  for (const [x, y] of [
    [100, 100],
    [200, 100],
    [200, 200],
  ] as const)
    click(x, y)
  expect(button('Create this place')).toBeDisabled()
  await user.type(screen.getByLabelText('Credit'), ' Ada ')
  await user.click(button('Create this place'))
  expect(await screen.findByText('The outline crosses itself.')).toBeVisible()
  expect(nth(changes(), 0)[1]).toMatchObject({ task: { kind: 'plain', credit: 'Ada', height: 0 } })
  expect(screen.getByLabelText('Credit')).toHaveValue(' Ada ')
})

it('[V6] sends an own model with the three spots', async () => {
  await sendForms()
  const { user, asked } = await drawing({ 'POST /models': () => VERSION })
  await user.click(screen.getByRole('radio', { name: 'Own 3D model' }))
  const file = new File(['glTF'], 'platz.glb')
  fireEvent.submit(nth(screen.getAllByText('Upload the model'), 0))
  const choose = (...files: unknown[]) => user.upload(screen.getByLabelText('Model'), files as never)
  await choose(file)
  await choose()
  await choose(file)
  await user.selectOptions(screen.getByLabelText('Which way is up in the model?'), 'z')
  const fields = ['Model X', 'Model Y', 'Model Z', 'East', 'North', 'Height']
  for (const spot of [1, 2, 3])
    for (const [index, field] of fields.entries())
      fireEvent.change(screen.getByLabelText(`Spot ${spot}, ${field}`), {
        target: { value: `${spot}${index}` },
      })
  expect(button('Upload the model')).toBeDisabled()
  await user.type(screen.getByLabelText('Credit'), ' ')
  expect(button('Upload the model')).toBeDisabled()
  await user.type(screen.getByLabelText('Credit'), 'Ada')
  expect(button('Upload the model')).toBeEnabled()
  await choose()
  expect(button('Upload the model')).toBeDisabled()
  expect(screen.getByText(/at most 100 MB/)).toBeVisible()
  const heavy = Object.defineProperty(new File(['glTF'], 'huge.glb'), 'size', { value: 100_000_001 })
  await choose(heavy)
  expect(screen.getByText(/larger than 100 MB/)).toBeVisible()
  expect(button('Upload the model')).toBeDisabled()
  Object.defineProperty(file, 'size', { value: 100_000_000 })
  await choose(file)
  expect(screen.queryByText(/larger than 100 MB/)).toBeNull()
  await user.click(button('Upload the model'))
  await waitFor(() => {
    expect(asked.some(({ path }) => path.endsWith(`${IMPORTS}/models`))).toBe(true)
  })
  const sent = String(asked.find(({ method }) => method === 'POST')?.body)
  expect(sent).toContain('filename="platz.glb"')
  const task = JSON.parse(/\{.*\}/.exec(sent)?.[0] ?? '') as { reference_points: object[] }
  expect(task).toMatchObject({ kind: 'model', up_axis: 'z', credit: 'Ada' })
  expect(task.reference_points[1]).toEqual({ model: [20, 21, 22], position: { e: 23, n: 24, h: 25 } })
})

it('[V4] shows how an import goes on, by itself', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let state: 'working' | 'ready' = 'working'
  openStudio(PAGE, { 'GET /places': () => [{ ...PLACE, versions: [{ ...VERSION, state }] }] })
  expect(await screen.findByText('Being imported')).toBeVisible()
  state = 'ready'
  await vi.advanceTimersByTimeAsync(3000)
  expect(await screen.findByText('Ready')).toBeVisible()
  vi.useRealTimers()
})

it('[V3] says what is wrong with a place, and lets one try again', async () => {
  const problems = [{ code: 'made_up', message: 'The model is flat.' }]
  const { user } = openStudio(PAGE, {
    'GET /places': () => [{ ...PLACE, versions: [{ ...VERSION, state: 'refused', problems }] }],
  })
  expect(await screen.findByText('The model is flat.')).toBeVisible()
  expect(screen.getByText('Needs a change')).toBeVisible()
  await user.click(button('New version'))
  expect(screen.getByRole('application')).toBeVisible()
  await user.click(button('Close'))
  expect(screen.queryByRole('application')).toBeNull()
})

it('[V2] reviewers see the places, and make none', async () => {
  openStudio(PAGE, { ...AS_REVIEWER, 'GET /places': () => [NEW] })
  expect(await screen.findByRole('heading', { name: 'Turbinenplatz' })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Create place' })).toBeNull()
  expect(screen.queryByRole('application')).toBeNull()
})
