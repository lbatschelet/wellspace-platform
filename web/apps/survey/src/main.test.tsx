import { act, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { serve } from '../../../tests/server'
import { SURVEY } from '../../../tests/survey-world'
import { IDLE_MS } from './kiosk'

vi.mock('@wellspace/viewer', () => ({
  createViewer: () => ({
    load: () => new Promise(() => undefined),
    ...Object.fromEntries(
      ['show', 'focus', 'setMarkers', 'setDraft', 'setPlacing', 'setFloor', 'dispose'].map((name) => [
        name,
        vi.fn(),
      ]),
    ),
  }),
}))

/** Opens the page at this address, as the browser does. */
async function visit(path: string, body = '<div id="app"></div>') {
  window.history.replaceState(null, '', path)
  document.body.innerHTML = body
  vi.resetModules()
  await act(() => import('./main'))
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it("remembers on a person's own device, apart for every survey", async () => {
  serve({ 'GET /heat': () => SURVEY })
  await visit('/s/heat')
  await screen.findByRole('dialog', { name: 'Heat' })
  expect(Object.keys(localStorage)).toEqual(['wellspace:heat:language'])
})

it('[A17] remembers nothing on a shared tablet, and starts over by itself', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const reload = vi.spyOn(window.history, 'go').mockReturnValue()
  serve({ 'GET /heat': () => SURVEY })
  await visit('/kiosk/heat')
  await screen.findByRole('dialog', { name: 'Heat' })
  expect(localStorage).toHaveLength(0)
  expect(reload).not.toHaveBeenCalled()
  vi.advanceTimersByTime(IDLE_MS)
  expect(reload).toHaveBeenCalledWith(0)
})

it('says so at an address without a survey', async () => {
  await visit('/s/')
  expect(await screen.findByRole('main')).toHaveTextContent('Wellspace')
})

it('does nothing on a page that has no room for it', async () => {
  await visit('/s/heat', '')
  expect(document.body).toBeEmptyDOMElement()
})
