import type { NewSubmission } from '@wellspace/api'
import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { open, type Setup, SPOT, words } from '../../../tests/survey-world'

const button = (name: string) => screen.getByRole('button', { name })

afterEach(() => vi.useRealTimers())

/** Somebody reads the info, marks a spot and answers. */
async function takePart(app: ReturnType<typeof open>, remark: string) {
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  await waitFor(() => {
    expect(button(words.add)).toBeEnabled()
  })
  app.tap('onPlace', SPOT)
  await app.user.click(button(words.confirm))
  await screen.findByRole('dialog', { name: words.mySpot })
  await app.toLastQuestion()
  await app.user.type(screen.getByRole('textbox'), remark)
  await app.user.click(button(words.save))
  return within(await screen.findByRole('dialog', { name: words.thanks }))
}

const openTablet = (setup: Setup = {}) => open({ address: { kiosk: true }, ...setup })

it('[U8] begins anew for the next person, who sees nothing of the one before', async () => {
  const app = openTablet()
  const thanks = await takePart(app, 'Von mir')
  expect(thanks.queryByRole('button', { name: words.done })).toBeNull()
  await app.user.click(thanks.getByRole('button', { name: words.nextPerson }))
  expect(screen.getByRole('dialog', { name: 'Hitze' })).toBeInTheDocument()
  expect(app.viewer.told.dispose).toHaveBeenCalledOnce()
  expect(app.viewer.told.setMarkers).toHaveBeenLastCalledWith([])
  await takePart(app, 'Von jemand anderem')
  // A visit of its own, so that nobody counts as somebody else.
  expect(app.asked.filter(({ method }) => method === 'POST')).toHaveLength(2)
})

it('[U8] offers the next person to begin also from the map, once somebody has answered', async () => {
  const app = openTablet()
  const thanks = await takePart(app, 'Von mir')
  await app.user.click(thanks.getByRole('button', { name: words.close }))
  expect(screen.queryByText(words.finished)).toBeNull()
  await app.user.click(button(words.nextPerson))
  await app.user.click(await screen.findByRole('button', { name: words.start }))
  expect(await screen.findByText(words.guide)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: words.nextPerson })).toBeNull()
})

it('[U8] still sends the answer of the one before when the internet is back', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let online = false
  const app = openTablet({
    replies: {
      'PUT /submissions/.*': () =>
        online ? { id: 'x', saved_at: '', waits_for_approval: false } : new Response(null, { status: 503 }),
    },
  })
  const thanks = await takePart(app, 'Von mir')
  await app.user.click(thanks.getByRole('button', { name: words.nextPerson }))
  online = true
  const before = app.asked.length
  await vi.advanceTimersByTimeAsync(60_000)
  const again = app.asked.slice(before).filter(({ method }) => method === 'PUT')
  expect(again).toHaveLength(1)
  expect((again[0]?.body as NewSubmission).answers).toContainEqual({
    ...{ question: 'note', state: 'answered', value: 'Von mir' },
  })
})

it('has no button for the next person on a device of one’s own', async () => {
  const app = open()
  const thanks = await takePart(app, 'Von mir')
  expect(thanks.queryByRole('button', { name: words.nextPerson })).toBeNull()
  await app.user.click(thanks.getByRole('button', { name: words.done }))
  expect(screen.queryByRole('button', { name: words.nextPerson })).toBeNull()
})

it('[A17] leads nowhere from the info on a shared tablet', async () => {
  const survey = { info: { de: 'Mehr auf https://example.org.' } }
  const own = open({ survey })
  expect(await screen.findByRole('link', { name: 'https://example.org' })).toBeInTheDocument()
  own.view.unmount()
  openTablet({ survey })
  await screen.findByRole('button', { name: words.start })
  expect(screen.queryByRole('link')).toBeNull()
})
