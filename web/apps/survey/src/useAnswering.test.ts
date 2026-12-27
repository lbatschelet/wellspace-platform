import { act, renderHook } from '@testing-library/react'
import { type Api, createApi, type Survey } from '@wellspace/api'
import { beforeEach, expect, it, vi } from 'vitest'

import { useAnswering } from './useAnswering'
import { words } from '../../../tests/survey-world'

const survey = { version: 1, info: {}, consent: {}, default_language: 'de' } as unknown as Survey
const spot = { e: 2_681_250, n: 1_249_250, h: 402 }
/** The stations at which visits began, in this order. */
let begun: unknown[]
let session: { read: (key: string) => unknown; write: (key: string, value: unknown) => void }
let api: Api

beforeEach(() => {
  begun = []
  const written = new Map<string, unknown>()
  session = { read: (key) => written.get(key) ?? null, write: (key, value) => void written.set(key, value) }
  vi.stubGlobal('fetch', async (request: Request) => {
    const { station } = (await request.json()) as { station: string | null }
    begun.push(station)
    return Response.json({ id: `visit at ${station}`, version: 1, shown: [] })
  })
  api = createApi('http://test')
})

/** Opens the address of a station in the same browser tab, and chooses a spot. */
async function answerAt(station: string | null) {
  const { result } = renderHook(() =>
    useAnswering({
      address: { survey: 'heat', station, kiosk: false },
      services: { api, device: session, session } as never,
      ...{ survey, outbox: {} as never, language: 'de', words },
    }),
  )
  await act(async () => {
    result.current.confirm({ position: spot, floor: '' })
    await new Promise((resolve) => setTimeout(resolve, 20))
  })
  return result.current.mode
}

it('begins a new visit at another station, so that answers never count for the first one', async () => {
  await expect(answerAt('a')).resolves.toMatchObject({ visit: { id: 'visit at a' } })
  await expect(answerAt('b')).resolves.toMatchObject({ visit: { id: 'visit at b' } })
  await expect(answerAt(null)).resolves.toMatchObject({ visit: { id: 'visit at null' } })
})

it('goes on with the same visit at the same station', async () => {
  await answerAt('a')
  await expect(answerAt('a')).resolves.toMatchObject({ visit: { id: 'visit at a' } })
  expect(begun).toEqual(['a'])
})
