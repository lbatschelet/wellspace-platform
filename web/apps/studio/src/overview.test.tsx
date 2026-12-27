import type { StudioSurvey } from '@wellspace/api'
import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { around } from '../../../tests/in-front'
import { SUBMISSION } from '../../../tests/answers-world'
import type { Reply } from '../../../tests/server'
import { answers, openStudio, PUBLISHED, SURVEY } from '../../../tests/studio-world'

const PAGE = '/projects/p1/surveys/s1'
const STATION = {
  key: 'bench',
  name: { de: 'Bank' },
  position: null,
  view: null,
  questionnaire: null,
  retired: false,
}
const SEEN = {
  shelves: answers([], 7, { waiting: 0 }).shelves,
  days: [
    { day: '2027-06-01', begun: 4, sent: 3, answers: 5 },
    { day: '2027-06-03', begun: 2, sent: 1, answers: 2 },
  ],
  stations: [
    { station: '', begun: 1, sent: 1, answers: 1 },
    { station: 'bench', begun: 3, sent: 2, answers: 5 },
    { station: 'gone', begun: 2, sent: 1, answers: 1 },
  ],
}
const LIVE: StudioSurvey = { ...SURVEY, published: [PUBLISHED] }

function open(survey: Partial<StudioSurvey> = {}, seen: object = {}, more: Record<string, Reply> = {}) {
  return openStudio(PAGE, {
    'GET /surveys/s1': () => ({ ...LIVE, ...survey }),
    'GET /overview': () => ({ ...SEEN, ...seen }),
    ...more,
  })
}

const withBench = { document: { ...SURVEY.document, stations: [STATION] } }
const cells = (name: string) =>
  within(screen.getByRole('region', { name, hidden: true }))
    .getAllByRole('row', { hidden: true })
    .map((line) => [...line.children].map((cell) => cell.textContent))
const bars = () => [...document.querySelectorAll<HTMLElement>('[data-span]')]
const toDo = async () => {
  const title = await screen.findByRole('heading', { name: 'Still to do' })
  return around(title, 'section').queryAllByRole('link')
}

beforeEach(() => {
  vi.useFakeTimers({ now: new Date('2027-06-04T10:00:00Z'), toFake: ['Date'] })
})
afterEach(() => {
  vi.useRealTimers()
})

it('[V11] says how much came in', async () => {
  open()
  expect(await screen.findByRole('heading', { name: 'Hitze', level: 1 })).toBeVisible()
  const figures = screen.getAllByRole('definition').map((value) => value.parentElement?.textContent)
  expect(figures).toEqual(['Answers7', 'Visits begun6', 'Visits with answers4'])
})

it('[V11] draws a bar for every day until today', async () => {
  open()
  expect(await screen.findByText('Most on 1 Jun 2027: 5 answers')).toBeVisible()
  const days = ['2027-06-01', '2027-06-02', '2027-06-03', '2027-06-04']
  expect(bars().map((bar) => bar.dataset.span)).toEqual(days)
})

it('ends with the last answer once the survey is closed', async () => {
  open({ open: false })
  await screen.findByText(/^Most on/)
  expect(bars()).toHaveLength(3)
})

it('[V11] has all days in a table, the newest first', async () => {
  open()
  await screen.findByText('All days as a table')
  expect(cells('Answers over time')).toEqual([
    ['Day', 'Visits begun', 'Visits with answers', 'Answers'],
    ['3 Jun 2027', '2', '1', '2'],
    ['1 Jun 2027', '4', '3', '5'],
  ])
})

it('[V11] counts every station, also one nobody used and one that is gone', async () => {
  const unused = { ...STATION, key: 'tree', name: {} }
  open({ document: { ...SURVEY.document, stations: [unused, STATION] } })
  await screen.findByRole('region', { name: 'Stations' })
  expect(cells('Stations')).toEqual([
    ['Station', 'Visits begun', 'Visits with answers', 'Answers'],
    ['tree', '0', '0', '0'],
    ['Bank', '3', '2', '5'],
    ['Without a station', '1', '1', '1'],
    ['gone', '2', '1', '1'],
  ])
  expect(screen.queryByRole('link', { name: 'gone' })).toBeNull()
})

it('has no table of stations where there are none', async () => {
  open({}, { stations: [SEEN.stations[0]] })
  await screen.findByText('All days as a table')
  expect(screen.queryByRole('region', { name: 'Stations' })).toBeNull()
})

it('keeps the numbers of stations that are all gone', async () => {
  open()
  expect(await screen.findByRole('region', { name: 'Stations' })).toBeVisible()
})

it('shows a station also if it is the only one and nobody else came', async () => {
  open(withBench, { stations: [SEEN.stations[1]] })
  expect(await screen.findByRole('region', { name: 'Stations' })).toBeVisible()
})

it.each([
  ['Bank', 'bench'],
  ['Without a station', ''],
])('leads from the station "%s" to its answers', async (name, station) => {
  const { user, asked } = open(withBench, {}, { 'GET /submissions': () => answers([SUBMISSION]) })
  await user.click(await screen.findByRole('link', { name }))
  await screen.findByRole('heading', { name: 'Answers', level: 1 })
  const { query } = asked.find(({ path }) => path.endsWith('/submissions')) ?? {}
  expect([query?.station, query?.shelf]).toEqual([station, 'all'])
})

it('[V11] says that nothing came in yet, but counts visits without answers', async () => {
  const { view } = open({}, { days: [], stations: [] })
  expect(await screen.findByText('Nothing came in yet')).toBeVisible()
  expect(screen.queryByText('Visits begun')).toBeNull()
  view.unmount()
  open({}, { days: [{ day: '2027-06-01', begun: 1, sent: 0, answers: 0 }] })
  expect(await screen.findByText('All days as a table')).toBeVisible()
  expect(bars()).toHaveLength(0)
})

it('[V11] leads to the answers that wait for approval', async () => {
  const { user, asked } = open({}, { shelves: { ...SEEN.shelves, waiting: 3 } })
  await user.click(await screen.findByRole('link', { name: 'Answers waiting for approval: 3' }))
  await screen.findByRole('heading', { name: 'Answers', level: 1 })
  const { query } = asked.find(({ path }) => path.endsWith('/submissions')) ?? {}
  expect([query?.station, query?.shelf]).toEqual([undefined, 'waiting'])
})

it('[V4] counts again after a decision', async () => {
  let waiting = 1
  const { user } = open(
    {},
    {},
    {
      'GET /overview': () => ({ ...SEEN, shelves: { ...SEEN.shelves, waiting } }),
      'GET /submissions': () => answers([SUBMISSION]),
      'POST /submissions/approval': () => {
        waiting = 0
        return new Response(null, { status: 204 })
      },
    },
  )
  await user.click(await screen.findByRole('link', { name: 'Answers waiting for approval: 1' }))
  await user.click(await screen.findByRole('button', { name: /^Approve the answer/ }))
  await user.click(screen.getByRole('link', { name: 'Hitze' }))
  expect(await screen.findByText('Nothing at the moment.')).toBeVisible()
})

it('[V11] says what keeps a draft from the participants', async () => {
  const problem = { code: 'made_up', message: 'Missing.', where: '' }
  const missing = { 'GET /problems': () => ({ problems: [problem, problem] }) }
  const cases: [Partial<StudioSurvey>, Record<string, Reply>, string[]][] = [
    [{ published: [] }, missing, ['Missing before you can publish: 2']],
    [{ published: [] }, {}, ['The survey is ready, but not published yet.']],
    [
      { published: [{ ...PUBLISHED, changed: true }] },
      {},
      ['Your later changes are not visible to them yet.'],
    ],
    [{}, {}, []],
  ]
  for (const [survey, more, expected] of cases) {
    const { view } = open(survey, {}, more)
    const links = await toDo()
    expect(links.map((link) => link.textContent)).toEqual(expected)
    for (const link of links) expect(link).toHaveAttribute('href', `/studio${PAGE}/edit`)
    expect(screen.queryAllByText('Nothing at the moment.')).toHaveLength(expected.length === 0 ? 1 : 0)
    view.unmount()
  }
})

it('leads to the survey only once participants can see it', async () => {
  const { view } = open()
  expect(await screen.findByRole('link', { name: 'Open survey' })).toHaveAttribute('href', '/s/hitze-1a2b')
  expect(screen.getByText('Open')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Edit survey' })).toHaveAttribute('href', `/studio${PAGE}/edit`)
  expect(screen.getByRole('link', { name: 'See answers' })).toHaveAttribute('href', `/studio${PAGE}/answers`)
  view.unmount()
  open({ published: [] })
  expect(await screen.findByText('Draft')).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Open survey' })).toBeNull()
})

it('is reached from the list of surveys and from the editor', async () => {
  const summary = { ...{ id: 's1', key: 'hitze', title: { de: 'Hitze' }, open: true, published: 1 } }
  const { user } = openStudio('/projects/p1', {
    'GET /projects/p1/surveys': () => [{ ...summary, answers: 1, waiting: 0 }],
  })
  await user.click(await screen.findByRole('link', { name: 'Overview' }))
  await screen.findByText('Still to do')
  await user.click(await screen.findByRole('link', { name: 'Edit survey' }))
  await screen.findByRole('textbox', { name: /^Title/ })
  expect(await screen.findByRole('link', { name: 'See answers' })).toHaveAttribute(
    'href',
    `/studio${PAGE}/answers`,
  )
  await user.click(screen.getByRole('link', { name: 'Overview' }))
  expect(await screen.findByText('Still to do')).toBeVisible()
})
