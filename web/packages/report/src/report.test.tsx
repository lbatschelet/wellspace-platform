import { createApi } from '@wellspace/api'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'

import { later } from '../../../tests/later'
import { type Reply, serve } from '../../../tests/server'
import { NOTHING, ReportForm, type ReportWords } from '.'

const WORDS: ReportWords = {
  ...{ reportWho: 'Who reads it', reportKind: 'Kind', reportProblem: 'Problem', reportIdea: 'Idea' },
  ...{ reportOther: 'Other', reportText: 'Text', reportHelp: 'What happened?', reportContact: 'Contact' },
  ...{ reportDetails: 'Goes with it', reportSend: 'Send', reportThanks: 'Thank you!' },
  ...{ reportTooMany: 'Later, please.', failed: 'That did not work.' },
}
const VERSION = '4be91b4f00d5a1e4be91b4f00d5a1e4be91b4f00'

function Kept({ page }: { page: string }) {
  const [written, onWrite] = useState(NOTHING)
  return (
    <>
      <ReportForm api={createApi()} words={WORDS} language="de" {...{ page, written, onWrite }} />
      <div role="note">{written.text}</div>
    </>
  )
}

function open(replies: Record<string, Reply> = {}) {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Browser '.repeat(80))
  const asked = serve({
    'GET /version': new Response(VERSION),
    'POST /api/reports': () => null,
    ...replies,
  })
  render(<Kept page="/s/heat" />)
  return { user: userEvent.setup(), sent: () => asked.filter(({ method }) => method === 'POST') }
}

const send = () => screen.getByRole('button', { name: 'Send' })
const text = () => screen.getByRole('textbox', { name: 'Text' })
const facts = () => screen.getAllByRole('listitem').map((item) => item.textContent)

it('[U12] shows what goes with a report before it is sent, and sends just that', async () => {
  const { user, sent } = open()
  expect(screen.getByText('Who reads it')).toBeVisible()
  await screen.findByText('Wellspace 4be91b4')
  const browser = 'Browser '.repeat(80).slice(0, 500)
  expect(facts()).toEqual(['/s/heat', browser, '1024 × 768', 'de', 'Wellspace 4be91b4'])
  expect(send()).toBeDisabled()
  await user.type(text(), ' ')
  expect(send()).toBeDisabled()
  await user.type(text(), 'It hangs')
  await user.type(screen.getByRole('textbox', { name: 'Contact' }), 'a@example.org')
  await user.click(send())
  expect(await screen.findByText('Thank you!')).toBeVisible()
  expect(sent().map(({ body }) => body)).toEqual([
    {
      ...{ kind: 'problem', text: ' It hangs', contact: 'a@example.org', website: '' },
      details: { page: '/s/heat', browser, screen: '1024 × 768', language: 'de', version: '4be91b4' },
    },
  ])
})

it('asks what happened only for a problem', async () => {
  const { user, sent } = open()
  expect(screen.getByText('What happened?')).toBeVisible()
  await user.click(screen.getByRole('radio', { name: 'Idea' }))
  expect(screen.queryByText('What happened?')).toBeNull()
  expect(screen.getByRole('radio', { name: 'Idea' })).toBeChecked()
  expect(screen.getByRole('radio', { name: 'Problem' })).not.toBeChecked()
  await user.type(text(), 'More trees')
  await user.click(send())
  await screen.findByText('Thank you!')
  expect(sent()[0]?.body).toMatchObject({ kind: 'idea', text: 'More trees' })
})

it('sends what a program wrote into the hidden field', async () => {
  const { user, sent } = open()
  const hidden = screen.getByRole('textbox', { name: 'Website', hidden: true })
  expect(hidden).not.toBeVisible()
  expect(hidden).toHaveAttribute('tabindex', '-1')
  await user.type(text(), 'Buy')
  fireEvent.change(hidden, { target: { value: 'x' } })
  await user.click(send())
  await screen.findByText('Thank you!')
  expect(sent()[0]?.body).toMatchObject({ website: 'x' })
})

it('does without the version where the server does not say it', async () => {
  let asked = 0
  const reply = () => {
    asked += 1
    return new Response('<p>4be91b4</p>', { status: 404 })
  }
  open({ 'GET /version': reply })
  await waitFor(() => {
    expect(asked).toBe(1)
  })
  expect(facts()).toHaveLength(4)
  open({ 'GET /version': null })
  expect(await screen.findAllByText('/s/heat')).toHaveLength(2)
})

it.each([
  { reply: 429, message: 'Later, please.' },
  { reply: 500, message: 'That did not work.' },
  { reply: null, message: 'That did not work.' },
])('keeps what was written if it could not be sent: $reply', async ({ reply, message }) => {
  const { user } = open({ 'POST /api/reports': reply })
  await user.type(text(), 'It hangs')
  await user.click(send())
  expect(await screen.findByRole('alert')).toHaveTextContent(message)
  expect(text()).toHaveValue('It hangs')
  expect(send()).toBeEnabled()
})

it('forgets what went wrong once it is sent again, and what was written once it has arrived', async () => {
  const second = later<null>()
  let attempts = 0
  const { user } = open({
    'POST /api/reports': () => (++attempts === 1 ? new Response('{}', { status: 500 }) : second.promise),
  })
  await user.type(text(), 'It hangs')
  await user.click(send())
  await screen.findByRole('alert')
  await user.click(send())
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByRole('note')).toHaveTextContent('It hangs')
  second.resolve(null)
  await screen.findByText('Thank you!')
  expect(screen.getByRole('note')).toBeEmptyDOMElement()
})

it('does not load the page again when it is sent', () => {
  open()
  const form = send().closest('form')
  if (!form) throw new Error('unreachable: the button stands in the form')
  expect(fireEvent.submit(form)).toBe(false)
})

it('takes a report once, however often one clicks', async () => {
  const reply = later<null>()
  const { user, sent } = open({ 'POST /api/reports': () => reply.promise })
  await user.type(text(), 'It hangs')
  await user.click(send())
  expect(send()).toBeDisabled()
  expect(text()).toBeDisabled()
  reply.resolve(null)
  expect(await screen.findByText('Thank you!')).toBeVisible()
  expect(sent()).toHaveLength(1)
})
