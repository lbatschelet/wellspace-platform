import { createApi, type OthersAnswer, type Survey, type Visit } from '../packages/api/src/index.ts'
import type { CreateViewer, Place, Position, ViewerEvents } from '../packages/viewer/src/index.ts'
import { act, render, screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { expect, vi } from 'vitest'

import { type Reply, serve } from './server'

import type { Address } from '../apps/survey/src/address'
import { App } from '../apps/survey/src/App'
import { passing } from '../apps/survey/src/files'
import { forgetful } from '../apps/survey/src/memory'
import { wordsOf } from '../apps/survey/src/words'
import start from '../../server/src/wellspace/wording/start.json'

/** A survey with a server and a 3D view that only write down what they are asked for. */

export const SPOT: Position = { e: 2_681_250, n: 1_249_250, h: 402 }

const base = { help: {}, about_person: false, retired: false }

export const SURVEY: Survey = {
  version: 1,
  title: { de: 'Hitze', en: 'Heat' },
  languages: ['de', 'en'],
  default_language: 'de',
  info: { de: 'Worum es geht' },
  logos: [],
  consent: {},
  project: { name: 'wellspace zürich', slanted: 'wellspace', field: '#1f7a5c', on_field: '#ffffff' },
  place: '/places/1/place.json',
  palette: 'default',
  marker_question: 'mood',
  others_shown: false,
  others_need_approval: false,
  floors: [],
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
  words: start,
}

export const words = wordsOf(SURVEY, 'de')

export const VISIT: Visit = {
  id: 'visit-1',
  version: 1,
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
  size: { first_view_bytes: 1, total_bytes: 1 },
}

/** Every app has a server of its own. */
let opened = 0

/** `replies` maps "METHOD end-of-path" to what the server says. */
export interface Setup {
  survey?: Partial<Survey>
  visit?: Partial<Visit>
  others?: OthersAnswer[]
  address?: Partial<Address> | null
  replies?: Record<string, Reply>
  place?: Partial<Place> | 'broken'
}

/** The 3D view, seen from the app: what it was told, and what a person does in it. */
export function fakeViewer(place: Setup['place']) {
  const told = {
    ...{ load: vi.fn(), setMarkers: vi.fn(), setDraft: vi.fn(), setPlacing: vi.fn() },
    ...{ setFloor: vi.fn(), show: vi.fn(), focus: vi.fn(), view: vi.fn(), dispose: vi.fn() },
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
  const home = `http://app-${++opened}`
  const asked = serve(
    {
      'GET /heat': () => survey,
      'GET /answers': () => setup.others ?? [],
      'POST /visits': () => ({ ...VISIT, ...setup.visit }),
      'PUT /submissions/.*': () => ({ id: 'x', saved_at: '', waits_for_approval: false }),
      'POST /files/.*': () => null,
      'DELETE /submissions/.*': () => null,
      ...setup.replies,
    },
    home,
  )
  const viewer = fakeViewer(setup.place)
  const device = forgetful()
  const session = forgetful()
  const files = passing()
  const api = createApi(home)
  const address =
    setup.address === null ? null : { survey: 'heat', station: null, kiosk: false, ...setup.address }
  const show = (at: Address | null = address, createViewer = viewer.create) =>
    render(<App address={at} services={{ api, createViewer, device, session, files }} />)
  const view = show()
  const user = userEvent.setup()
  return {
    ...{ asked, viewer, device, session, files, view, address, show, user },
    /** Goes past all questions but the last one, without an answer. */
    toLastQuestion: async () => {
      while (screen.queryByRole('button', { name: words.next })) {
        await user.click(screen.getByRole('button', { name: words.next }))
      }
    },
    /** What a person does in the 3D view. */
    tap: (event: keyof ViewerEvents, what?: unknown) => {
      act(() => (viewer.events[event] as ((given: unknown) => void) | undefined)?.(what))
    },
  }
}

/** Opens the survey, reads the info and taps a spot. */
export async function atSpot(setup: Setup = {}) {
  const app = open(setup)
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(screen.getByRole('button', { name: words.add })).toBeEnabled()
  })
  await app.user.click(screen.getByRole('button', { name: words.add }))
  app.tap('onPlace', SPOT)
  await app.user.click(screen.getByRole('button', { name: words.confirm }))
  return app
}

/** The same, until the questions are there. */
export async function answering(setup: Setup = {}) {
  const app = await atSpot(setup)
  await screen.findByRole('dialog', { name: words.mySpot })
  return app
}
