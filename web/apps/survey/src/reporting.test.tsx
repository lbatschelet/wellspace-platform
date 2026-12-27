import { screen } from '@testing-library/react'
import { beforeEach, expect, it } from 'vitest'

import { open, words } from '../../../tests/survey-world'
import { wordsAlone } from './words'

const button = (name: string) => screen.getByRole('button', { name })
const text = () => screen.getByRole('textbox', { name: words.reportText })

beforeEach(() => {
  window.history.replaceState(null, '', '/s/heat')
})

it('[U12] takes a report from the information, and keeps what is written when one closes it', async () => {
  const app = open({ replies: { 'POST /api/reports': () => null } })
  await app.user.click(await screen.findByRole('button', { name: words.report }))
  expect(screen.getByRole('dialog', { name: words.report })).toBeVisible()
  expect(screen.getByText('/s/heat')).toBeVisible()
  await app.user.type(text(), 'Es hängt')
  await app.user.click(button(words.close))
  expect(screen.getByRole('dialog', { name: 'Hitze' })).toBeVisible()
  await app.user.click(button(words.report))
  expect(text()).toHaveValue('Es hängt')
  await app.user.click(button(words.reportSend))
  expect(await screen.findByText(words.reportThanks)).toBeVisible()
  expect(app.asked.find(({ path }) => path === '/api/reports')?.body).toMatchObject({
    text: 'Es hängt',
    details: { page: '/s/heat', language: 'de' },
  })
  await app.user.click(button(words.close))
  await app.user.click(button(words.report))
  expect(text()).toHaveValue('')
})

it('[U12] leads to the form where there is no survey, or it could not be loaded', async () => {
  const name = wordsAlone('de').report
  const { view } = open({ address: null })
  const address = '/studio/report?from=/s/heat'
  expect(screen.getByRole('link', { name })).toHaveAttribute('href', address)
  view.unmount()
  open({ replies: { 'GET /heat': null } })
  expect(await screen.findByRole('link', { name })).toHaveAttribute('href', address)
})
