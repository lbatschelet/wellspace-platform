import { createApi, type OthersAnswer, type Survey, type Visit } from '../packages/api/src/index.ts'
import type { CreateViewer, Place, Position, ViewerEvents } from '../packages/viewer/src/index.ts'
import { act, render, screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { vi } from 'vitest'

import type { Address } from '../apps/survey/src/address'
import { App } from '../apps/survey/src/App'
import { forgetful } from '../apps/survey/src/memory'
import { wordsFor } from '../apps/survey/src/words'

/** A survey with a server and a 3D view that only write down what they are asked for. */

export const words = wordsFor('de')
export const SPOT: Position = { e: 2_681_250, n: 1_249_250, h: 402 }

const base = { help: {}, retired: false }

export const SURVEY: Survey = {
  version: 1,
  title: { de: 'Hitze', en: 'Heat' },
  languages: ['de', 'en'],
  default_language: 'de',
  info: { de: 'Worum es geht' },
  consent: {},
  project: { name: 'wellspace zürich', slanted: 'wellspace', field: '#1f7a5c', on_field: '#ffffff' },
  place: '/places/1/place.json',
  palette: 'default',
  marker_question: 'mood',
  others_shown: false,
  others_need_approval: false,
  stations: [
    { key: 'bench', name: { de: 'Bank' }, position: { ...SPOT, h: 410 }, view: null },
    { key: 'roof', name: { de: 'Dach' }, position: null, view: { target: SPOT, distance: 9, bearing: 90 } },
    { key: 'gate', name: { de: 'Tor' }, position: null, view: null },
  ],
  questions: [
    {
      ...base,
      ...{ key: 'mood', type: 'slider', min: 0, max: 100, step: 1 },
      ...{ label: { de: 'Stimmung' }, low: { de: 'schlecht' }, high: { de: 'gut' } },
    },
    { ...base, key: 'note', type: 'text', rows: 3, max_length: 100, label: { de: 'Bemerkung' } },
  ],
}

export const VISIT: Visit = {
  id: 'visit-1',
  version: 1,
  display: 'scroll',
  shown: [
    { question: 'mood', required: false },
    { question: 'note', required: true },
  ],
}

export const PLACE: Place = {
  format: 1,
  origin: SPOT,
  boundary: [],
  extent: { min: SPOT, max: SPOT },
  tileset: null,
  credits: [],
  start_view: { target: SPOT, distance: 100, bearing: 0 },
  floors: [],
  size: { first_view_bytes: 1, total_bytes: 1 },
}

export interface Asked {
  method: string
  path: string
  body: unknown
}

/** An answer, a status, a whole response, or null for no connection. */
type Reply = ((asked: Asked) => unknown) | number | Response | null

/** `replies` maps "METHOD end-of-path" to what the server says. */
export interface Setup {
  survey?: Partial<Survey>
  visit?: Partial<Visit>
  others?: OthersAnswer[]
  address?: Partial<Address> | null
  replies?: Record<string, Reply>
  place?: Partial<Place> | 'broken'
}

/** The button in the dialog on top, where several dialogs have one of that name. */
export function inFront(name: string): HTMLElement {
  const button = screen.getAllByRole('button', { name }).at(-1)
  if (!button) throw new Error('unreachable: getAll finds at least one')
  return button
}

export function serve(replies: Record<string, Reply>): Asked[] {
  const asked: Asked[] = []
  vi.stubGlobal('fetch', async (request: Request) => {
    const path = new URL(request.url).pathname
    const text = await request.text()
    const one = { method: request.method, path, body: text ? (JSON.parse(text) as unknown) : null }
    asked.push(one)
    const found = Object.entries(replies).find(([key]) => {
      const [method, end = ''] = key.split(' ')
      return method === request.method && new RegExp(`${end}$`).test(path)
    })
    const reply = found ? found[1] : 404
    if (reply === null) throw new TypeError('no connection')
    if (reply instanceof Response) return reply
    if (typeof reply === 'number') return new Response('{}', { status: reply })
    return new Response(JSON.stringify(reply(one)), { status: 200 })
  })
  return asked
}

/** The 3D view, seen from the app: what it was told, and what a person does in it. */
export function fakeViewer(place: Setup['place']) {
  const told = {
    ...{ load: vi.fn(), setMarkers: vi.fn(), setDraft: vi.fn(), setPlacing: vi.fn() },
    ...{ setFloor: vi.fn(), show: vi.fn(), view: vi.fn(), dispose: vi.fn() },
  }
  const events: ViewerEvents = {}
  told.load.mockImplementation(() =>
    place === 'broken' ? Promise.reject(new Error('gone')) : Promise.resolve({ ...PLACE, ...place }),
  )
  const create: CreateViewer = (_, wanted) => {
    Object.assign(events, wanted)
    return told
  }
  return { create, told, events }
}

/** Opens the survey as somebody with a German browser. */
export function open(setup: Setup = {}) {
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('de-CH')
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['de-CH'])
  const survey = { ...SURVEY, ...setup.survey }
  const asked = serve({
    'GET /heat': () => survey,
    'GET /answers': () => setup.others ?? [],
    'POST /visits': () => ({ ...VISIT, ...setup.visit }),
    'PUT /submissions/.*': () => ({ id: 'x', saved_at: '', waits_for_approval: false }),
    'DELETE /submissions/.*': () => null,
    ...setup.replies,
  })
  const viewer = fakeViewer(setup.place)
  const device = forgetful()
  const session = forgetful()
  const api = createApi('http://test')
  const address =
    setup.address === null ? null : { survey: 'heat', station: null, kiosk: false, ...setup.address }
  const show = (at: Address | null = address, createViewer = viewer.create) =>
    render(<App address={at} services={{ api, createViewer, device, session }} />)
  const view = show()
  return {
    ...{ asked, viewer, device, session, view, address, show, user: userEvent.setup() },
    /** What a person does in the 3D view. */
    tap: (event: keyof ViewerEvents, what?: unknown) => {
      act(() => (viewer.events[event] as ((given: unknown) => void) | undefined)?.(what))
    },
  }
}
