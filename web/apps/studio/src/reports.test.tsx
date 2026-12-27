import type { Report } from '@wellspace/api'
import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { around, inFront, nth } from '../../../tests/in-front'
import { AS_REVIEWER, NOON, openStudio, PERSON, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })

const HANGS: Report = {
  ...{ id: 'r1', kind: 'problem', text: 'Hi, Lea here. It hangs.', contact: 'lea@example.org' },
  details: { page: '/s/hitze', browser: 'Safari', screen: '390 × 844', language: 'de', version: '4be91b4' },
  ...{ created_at: NOON, done: false },
}
const TREES: Report = {
  ...{ id: 'r2', kind: 'idea', text: 'More trees', contact: '' },
  details: { page: '/studio/projects/p1', browser: 'Firefox', screen: '9 × 9', language: 'en', version: '' },
  ...{ created_at: NOON, done: false },
}

/** An administrator's studio, whose server remembers what is done and deleted. */
function openReports(path: string, ...reports: Report[]) {
  let kept = reports
  return openStudio(path, {
    'GET /session': () => ({ person: { ...PERSON, is_administrator: true } }),
    'GET /studio/reports': () => kept,
    'PUT /reports/r1': ({ body }) => {
      kept = kept.map((one) => (one.id === 'r1' ? { ...one, ...(body as object) } : one))
      return null
    },
    'DELETE /reports/r1': () => {
      kept = kept.filter(({ id }) => id !== 'r1')
      return null
    },
  })
}
const card = async (text: string) => around(await screen.findByText(text), 'section')

it('[V4] shows administrators what is to do, and what is done', async () => {
  const { user, changes } = openReports('', HANGS, TREES)
  await user.click(await screen.findByRole('link', { name: 'See 2 new reports' }))
  const hangs = await card(HANGS.text)
  expect(hangs.getByRole('heading', { name: 'Something does not work' })).toBeVisible()
  expect(hangs.getByRole('link', { name: 'lea@example.org' })).toHaveAttribute(
    'href',
    'mailto:lea@example.org',
  )
  expect(hangs.getByText(/^1 Jun 2027.* · \/s\/hitze · Safari · 390 × 844 · de · 4be91b4$/)).toBeVisible()
  const trees = await card(TREES.text)
  expect(trees.getByRole('heading', { name: 'An idea' })).toBeVisible()
  expect(trees.queryByRole('link')).toBeNull()
  expect(trees.getByText(/ · en$/)).toBeVisible()
  await user.click(hangs.getByRole('button', { name: 'Mark as done' }))
  await waitFor(() => {
    expect(screen.queryByText(HANGS.text)).toBeNull()
  })
  expect(screen.queryByText('Nothing here')).toBeNull()
  expect(screen.getByRole('radio', { name: 'To do (1)' })).toBeChecked()
  await user.click(screen.getByRole('radio', { name: 'Done (1)' }))
  expect(screen.queryByText(TREES.text)).toBeNull()
  await user.click(button('Not done yet'))
  expect(await screen.findByText('Nothing here')).toBeVisible()
  await user.click(screen.getByRole('radio', { name: 'To do (2)' }))
  expect(await screen.findByText(HANGS.text)).toBeVisible()
  expect(changes()).toEqual([
    ['PUT /reports/r1', { done: true }],
    ['PUT /reports/r1', { done: false }],
  ])
})

it('deletes a report after asking', async () => {
  const inDialog = () => within(screen.getByRole('dialog'))
  const { user, changes } = openReports('/reports', HANGS, { ...TREES, kind: 'other' })
  expect((await card(TREES.text)).getByRole('heading', { name: 'Something else' })).toBeVisible()
  await user.click((await card(HANGS.text)).getByRole('button', { name: 'Delete' }))
  await user.click(nth(inDialog().getAllByRole('button', { name: 'Cancel' }), 1))
  expect(changes()).toEqual([])
  await user.click((await card(HANGS.text)).getByRole('button', { name: 'Delete' }))
  await user.click(inDialog().getByRole('button', { name: 'Delete' }))
  await waitFor(() => {
    expect(screen.queryByText(HANGS.text)).toBeNull()
  })
  expect(changes()).toEqual([['DELETE /reports/r1', '']])
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V3] says why a report could not be changed', async () => {
  const { user } = openStudio('/reports', {
    'GET /studio/reports': () => [HANGS],
    'PUT /reports/r1': refusal('Not now.'),
    'DELETE /reports/r1': refusal('Not this one.'),
  })
  await user.click(await screen.findByRole('button', { name: 'Delete' }))
  await user.click(inFront('Delete'))
  expect(await screen.findByText('Not this one.')).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
  await user.click(button('Mark as done'))
  expect(await screen.findByText('Not now.')).toBeVisible()
})

it('counts only what is still to do, and for nobody but administrators', async () => {
  const { view } = openReports('', { ...HANGS, done: true })
  expect(await screen.findByRole('link', { name: 'See all reports' })).toBeVisible()
  view.unmount()
  const { asked } = openStudio('', AS_REVIEWER)
  await screen.findByRole('heading', { name: 'Your projects' })
  expect(asked.map(({ path }) => path)).not.toContain('/api/studio/reports')
})

/** What is filled in on GitHub's page for a new issue. */
async function issueFrom(report: Report) {
  const opened = vi.spyOn(window, 'open').mockReturnValue(null)
  const { user, view } = openReports('/reports', report)
  await user.click(await screen.findByRole('button', { name: 'Make an issue of it' }))
  const go = button('Go on to GitHub')
  const title = screen.getByRole('textbox', { name: 'Problem in one sentence' })
  const problem = screen.getByRole('textbox', { name: 'What happens, and what should happen instead?' })
  expect([title, problem].map((field) => (field as HTMLInputElement).value)).toEqual(['', ''])
  expect(go).toBeDisabled()
  fireEvent.change(title, { target: { value: ' The place & its map stand still ' } })
  expect(go).toBeDisabled()
  fireEvent.change(problem, { target: { value: ' ' } })
  expect(go).toBeDisabled()
  fireEvent.change(problem, { target: { value: 'On a phone.\n' } })
  fireEvent.change(title, { target: { value: ' ' } })
  expect(go).toBeDisabled()
  fireEvent.change(title, { target: { value: ' The place & its map stand still ' } })
  const facts = screen.getAllByRole('listitem').map((item) => item.textContent)
  await user.click(go)
  expect(screen.queryByRole('dialog')).toBeNull()
  view.unmount()
  const [address, ...how] = nth(opened.mock.calls, -1 + opened.mock.calls.length)
  expect(how).toEqual(['_blank', 'noopener'])
  return { address: new URL(String(address)), facts }
}

it('[V18] prepares a public issue, without the words, the address and the page of the person', async () => {
  const { address, facts } = await issueFrom(HANGS)
  expect(address.origin + address.pathname).toBe(
    'https://github.com/lbatschelet/wellspace-platform/issues/new',
  )
  const known = ['App: survey', 'Browser: Safari', 'Window: 390 × 844', 'Language: de', 'Version: 4be91b4']
  expect(facts).toEqual(known)
  expect(Object.fromEntries(address.searchParams)).toEqual({
    title: 'The place & its map stand still',
    body: `On a phone.\n\n${known.map((fact) => `- ${fact}`).join('\n')}`,
    labels: 'bug',
  })
})

it('says what kind of issue it is, if that is clear', async () => {
  const idea = await issueFrom(TREES)
  expect(idea.address.searchParams.get('labels')).toBe('enhancement')
  expect(idea.facts).toEqual(['App: studio', 'Browser: Firefox', 'Window: 9 × 9', 'Language: en'])
  const other = await issueFrom({ ...TREES, kind: 'other' })
  expect(other.address.searchParams.has('labels')).toBe(false)
})
