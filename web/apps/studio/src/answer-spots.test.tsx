import type { Submission } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { withQuestion } from './editor/document'
import { AT_NOON, DOCUMENT, PAGE, SUBMISSION, survey } from '../../../tests/answers-world'
import { nth } from '../../../tests/in-front'
import type { Reply } from '../../../tests/server'
import { answers, NOON, openStudio, PUBLISHED, SURVEY } from '../../../tests/studio-world'

const SHOW = /^Show where the answer of \d.*2027.* was given$/
const MAP = 'Map of the place with the spot of this answer'
const BOUNDARY = [
  [2_681_200, 1_249_200],
  [2_681_300, 1_249_200],
  [2_681_300, 1_249_260],
  [2_681_200, 1_249_260],
]
const AT = { e: 2_681_290, n: 1_249_250, h: 402 }
const map = () => screen.queryByRole('img', { name: MAP })
const pictures = () => [...document.querySelectorAll('image')].map((image) => image.getAttribute('href'))

beforeEach(() => {
  window.innerWidth = 1000
  window.innerHeight = 800
})

function open(items: Partial<Submission>[] = [{ position: AT }], replies: Record<string, Reply> = {}) {
  return openStudio(PAGE, {
    'GET /surveys/s1': () => ({ ...SURVEY, document: DOCUMENT, published: [PUBLISHED] }),
    'GET /submissions': () =>
      answers(items.map((item, index) => ({ ...SUBMISSION, id: `a${index}`, ...item }))),
    'GET /place.json': () => ({ boundary: BOUNDARY }),
    ...replies,
  })
}

/** Where the button seems to stand in the window. */
function standsAt(button: HTMLElement, left: number, top: number) {
  for (const element of [button, button.parentElement ?? button])
    element.getBoundingClientRect = () => new DOMRect(left, top, 42, 42)
}

const popup = () => document.querySelector<HTMLElement>('.answer-popup')

it('[V10] shows on a map where an answer was given, and fetches the place only then', async () => {
  const { user, asked } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  const places = () => asked.filter(({ path }) => path.endsWith('/place.json'))
  expect(button).toHaveAttribute('aria-expanded', 'false')
  expect(places()).toEqual([])
  await user.click(button)
  expect(await screen.findByRole('img', { name: MAP })).toBeVisible()
  expect(button).toHaveAttribute('aria-expanded', 'true')
  expect(places().map(({ path }) => path)).toEqual(['/places/v1/place.json'])
  // 40 m east and 20 m north of the middle, at half a metre for each point of the picture.
  const dot = document.querySelector('circle')
  expect([dot?.getAttribute('cx'), dot?.getAttribute('cy')]).toEqual(['240', '70'])
  expect(document.querySelector('polygon')?.getAttribute('points')).toBe('60,170 260,170 260,50 60,50')
  expect(screen.getByText(/^2.681.290 \/ 1.249.250$/)).toBeVisible()
  expect(screen.getByText('© swisstopo')).toBeVisible()
  await user.click(button)
  expect(map()).toBeNull()
  await user.click(button)
  expect(map()).toBeVisible()
  expect(places()).toHaveLength(1)
})

it('[V10] asks swisstopo for the same pictures whichever answer somebody looks at', async () => {
  const { user } = open([{}, { position: { e: 2_681_201, n: 1_249_201, h: 402 } }])
  const buttons = await screen.findAllByRole('button', { name: SHOW })
  await user.click(nth(buttons, 0))
  await screen.findByRole('img', { name: MAP })
  const first = pictures()
  expect(first[0]).toMatch(/^https:\/\/wmts\.geo\.admin\.ch\//)
  await user.click(nth(buttons, 1))
  expect(screen.getAllByRole('img', { name: MAP })).toHaveLength(1)
  expect(screen.getByText(/^2.681.201 \/ 1.249.201$/)).toBeVisible()
  expect(pictures()).toEqual(first)
})

it('shows the map while the mouse is on the button or on the map', async () => {
  const { user } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  standsAt(button, 100, 100)
  await user.hover(button)
  expect(popup()).toHaveStyle({ left: '100px', top: '142px' })
  const shown = await screen.findByRole('img', { name: MAP })
  fireEvent.pointerOut(button, { relatedTarget: shown })
  expect(map()).toBeVisible()
  fireEvent.pointerOut(shown, { relatedTarget: document.body })
  expect(map()).toBeNull()
  // A click keeps it.
  await user.hover(button)
  await user.click(button)
  await user.unhover(button)
  expect(map()).toBeVisible()
  await user.hover(button)
  await user.unhover(button)
  expect(map()).toBeVisible()
})

it('leaves it to the tap when a finger comes near', async () => {
  open()
  const button = await screen.findByRole('button', { name: SHOW })
  fireEvent.pointerOver(button, { pointerType: 'touch' })
  expect(popup()).toBeNull()
  fireEvent.pointerOut(button, { pointerType: 'touch' })
  expect(popup()).toBeNull()
  expect(button).toBeVisible()
})

it('closes the map with Escape, with a press elsewhere and when the page moves', async () => {
  const { user } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  const show = async () => {
    await user.click(button)
    return screen.findByRole('img', { name: MAP })
  }
  await user.click(await show())
  await user.keyboard('x')
  expect(map()).toBeVisible()
  await user.keyboard('{Escape}')
  expect(map()).toBeNull()
  await show()
  await user.click(screen.getByRole('heading', { name: 'Answers' }))
  expect(map()).toBeNull()
  await show()
  fireEvent.scroll(screen.getByRole('table'))
  expect(map()).toBeNull()
})

it('listens to the page only while the map is open', async () => {
  const listening = vi.spyOn(document, 'addEventListener')
  /** For each thing listened to, whether that is over. */
  const over = () =>
    listening.mock.calls.flatMap(([, , how]) =>
      typeof how === 'object' && how.signal ? [how.signal.aborted] : [],
    )
  const { user } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  expect(over()).toEqual([])
  await user.click(button)
  await screen.findByRole('img', { name: MAP })
  // The mouse was on it before the click.
  expect(over().slice(-3)).toEqual([false, false, false])
  await user.click(button)
  expect(new Set(over())).toEqual(new Set([true]))
})

it.each([
  ['below the button', 100, 100, { left: '100px', top: '142px' }],
  ['below the button where there is just enough room', 100, 478, { left: '100px', top: '520px' }],
  ['above it where there is no room below', 100, 700, { left: '100px', top: '420px' }],
  ['inside the window on the right', 900, 100, { left: '648px', top: '142px' }],
  ['inside the window on the left', -5, 100, { left: '8px', top: '142px' }],
])('puts the map %s', async (_, left, top, style) => {
  const { user } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  standsAt(button, left, top)
  await user.click(button)
  expect(popup()).toHaveStyle({ ...style, width: '344px' })
})

it('puts the map at the top of a window that is too low for it', async () => {
  window.innerHeight = 250
  const { user } = open()
  const button = await screen.findByRole('button', { name: SHOW })
  standsAt(button, 100, 200)
  await user.click(button)
  expect(popup()).toHaveStyle({ top: '8px' })
})

it('shows the map also in an opened line, for the version the answer was given in', async () => {
  const published = [
    PUBLISHED,
    { number: 2, at: NOON, changed: true, place: PUBLISHED.place.replace('v1', 'v2') },
  ]
  const { user, asked } = open([{}, { survey_version: 2 }], {
    'GET /surveys/s1': () => ({ ...SURVEY, document: DOCUMENT, published }),
  })
  for (const [index, place] of ['/places/v1/place.json', '/places/v2/place.json'].entries()) {
    await user.click(nth(await screen.findAllByRole('button', { name: AT_NOON }), index))
    await waitFor(() => {
      expect(screen.getAllByRole('img', { name: MAP })).toHaveLength(index + 1)
    })
    expect(asked.at(-1)?.path).toBe(place)
  }
})

it.each([
  ['the place cannot be fetched', { 'GET /place.json': 404 }],
  ['its version is not known', survey],
] as const)('[V3] says so if %s', async (_, replies) => {
  const { user } = open([{}], replies)
  await user.click(await screen.findByRole('button', { name: SHOW }))
  await waitFor(
    () => {
      expect(screen.getByText('The place could not be loaded.')).toBeVisible()
    },
    { timeout: 4000 },
  )
})

it('[V10] numbers the spots that somebody pointed at, as in the answer', async () => {
  const hot = QUESTION_TYPES.spots.create('hot', { de: 'Wo ist es heiss?' })
  const cool = QUESTION_TYPES.spots.create('cool', { de: 'Wo ist es kühl?' })
  const document = withQuestion(withQuestion(DOCUMENT, hot), cool)
  const value = [
    { ...AT, e: 2_681_250, n: 1_249_230, reason: 'Asphalt' },
    { ...AT, reason: null },
  ]
  const asked = [
    { question: 'hot', state: 'answered', value },
    { question: 'cool', state: 'skipped', value: null },
    { question: 'gone', state: 'answered', value: 'x' },
  ] as Submission['answers']
  const { user } = open([{ answers: asked }], {
    'GET /surveys/s1': () => ({ ...SURVEY, document, published: [PUBLISHED] }),
  })
  expect(await screen.findByText(/Spot 1: Asphalt, Spot 2/)).toBeVisible()
  await user.click(screen.getByRole('button', { name: SHOW }))
  await screen.findByRole('img', { name: MAP })
  const numbers = [...window.document.querySelectorAll('.answer-pointed text')]
  expect(numbers.map((text) => [text.textContent, text.getAttribute('x'), text.getAttribute('y')])).toEqual([
    ['1', '160', '110'],
    ['2', '240', '70'],
  ])
  const first = window.document.querySelector('.answer-pointed circle')
  expect([first?.getAttribute('cx'), first?.getAttribute('cy')]).toEqual(['160', '110'])
})
