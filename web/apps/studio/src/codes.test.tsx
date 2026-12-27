import type { StudioSurvey } from '@wellspace/api'
import { screen, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { around } from '../../../tests/in-front'
import { AS_REVIEWER, openStudio, PUBLISHED, SURVEY } from '../../../tests/studio-world'

const station = (key: string, name: Record<string, string>, retired = false) => ({
  ...{ key, name, retired, position: null, view: null, questionnaire: null },
})
const STATIONS = [station('bench', { de: 'Bank' }), station('old', { de: 'Alt' }, true), station('tree', {})]
const WITH_STATIONS: StudioSurvey = {
  ...{ ...SURVEY, published: [PUBLISHED] },
  document: { ...SURVEY.document, stations: STATIONS },
}

const HERE = window.location.origin
const NOT_YET = 'What you changed since publishing works only once you publish it.'

const open = (survey = WITH_STATIONS, more = {}) =>
  openStudio('/projects/p1/surveys/s1/qr-codes', { 'GET /surveys/s1': () => survey, ...more })
const card = async (name: string) => around(await screen.findByRole('heading', { name }), 'section')
const print = () => screen.getByRole('button', { name: 'Print the chosen ones' })
const chosen = () =>
  screen.getAllByRole('checkbox', { name: 'Print this one' }).map((box) => (box as HTMLInputElement).checked)

it('[V12] shows the link and the code of every station that is in use, and of the survey', async () => {
  open()
  const bench = await card('Bank')
  const phone = `${HERE}/s/hitze-1a2b/bench`
  expect(bench.getByRole('img', { name: `QR code for ${phone}` })).toBeVisible()
  expect(bench.getByRole('link', { name: phone.replace('http://', '') })).toHaveAttribute('href', phone)
  const headings = screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)
  expect(headings).toEqual(['Without a station', 'Bank', 'tree'])
  const whole = await card('Without a station')
  expect(whole.getByRole('img', { name: `QR code for ${HERE}/s/hitze-1a2b` })).toBeVisible()
  // On paper the survey is not called that, but only by its own title.
  expect(screen.getByText('Without a station')).toHaveClass('off-paper')
  expect(screen.getByText('Bank')).not.toHaveClass('off-paper')
  expect(whole.getByText('Hitze')).toHaveClass('on-paper')
})

it('[V12] copies the links and saves the code', async () => {
  const { user } = open()
  const bench = await card('Bank')
  await user.click(bench.getByRole('button', { name: 'Copy the link' }))
  expect(await navigator.clipboard.readText()).toBe(`${HERE}/s/hitze-1a2b/bench`)
  await user.click(bench.getByRole('button', { name: 'Copy the link for a tablet' }))
  expect(await navigator.clipboard.readText()).toBe(`${HERE}/kiosk/hitze-1a2b/bench`)
  const file = bench.getByRole('link', { name: 'Download QR code' })
  expect(file).toHaveAttribute('download', 'hitze-1a2b-bench.svg')
  const drawn = decodeURIComponent(file.getAttribute('href')?.split(',')[1] ?? '')
  // 29 squares for this address if a sixth of them may be lost, and an empty edge of 4 around them.
  expect(within(document.body).getByRole('img', { name: /bench$/ })).toHaveAttribute(
    'src',
    file.getAttribute('href'),
  )
  expect(drawn).toContain('viewBox="0 0 370 370"')
  expect(drawn).not.toMatch(/M[0-3]?0,/)
})

it('[V12] prints those that are chosen, at first all stations', async () => {
  const printed = vi.spyOn(window, 'print').mockImplementation(() => undefined)
  const { user } = open()
  const bench = await card('Bank')
  expect(chosen()).toEqual([false, true, true])
  await user.click(print())
  expect(printed).toHaveBeenCalledOnce()
  await user.click(bench.getByRole('checkbox'))
  await user.click((await card('Without a station')).getByRole('checkbox'))
  expect(chosen()).toEqual([true, false, true])
  const cards = [...document.querySelectorAll<HTMLElement>('.code')]
  expect(cards.map((entry) => entry.dataset.chosen)).toEqual(['true', 'false', 'true'])
  await user.click((await card('Without a station')).getByRole('checkbox'))
  await user.click((await card('tree')).getByRole('checkbox'))
  expect(print()).toBeDisabled()
})

it('prints the code of a survey without stations', async () => {
  open(SURVEY)
  await card('Without a station')
  expect(chosen()).toEqual([true])
  expect(print()).toBeEnabled()
})

it('prints several codes on a sheet, or one', async () => {
  const { user } = open()
  await card('Bank')
  const codes = () => document.querySelector<HTMLElement>('.codes')?.dataset.size
  expect(codes()).toBe('small')
  expect(screen.getByRole('radio', { name: 'Several on a sheet' })).toBeChecked()
  await user.click(screen.getByRole('radio', { name: 'One on each sheet' }))
  expect(codes()).toBe('large')
})

it('warns that a link may not work yet', async () => {
  const cases = [
    [[], 1],
    [[{ ...PUBLISHED, changed: true }], 1],
    [[PUBLISHED], 0],
  ] as const
  for (const [published, count] of cases) {
    const { view } = open({ ...WITH_STATIONS, published: [...published] })
    await card('Bank')
    expect(screen.queryAllByText(NOT_YET)).toHaveLength(count)
    view.unmount()
  }
})

it('[V2] is there for reviewers too, and leads back', async () => {
  const { user } = open(WITH_STATIONS, AS_REVIEWER)
  await card('Bank')
  expect(screen.getByRole('link', { name: 'Edit survey' })).toHaveAttribute(
    'href',
    '/studio/projects/p1/surveys/s1/edit',
  )
  await user.click(screen.getByRole('link', { name: 'Overview' }))
  await screen.findByText('Still to do')
  expect(screen.getByRole('link', { name: 'Links and QR codes' })).toHaveAttribute(
    'href',
    '/studio/projects/p1/surveys/s1/qr-codes',
  )
})
