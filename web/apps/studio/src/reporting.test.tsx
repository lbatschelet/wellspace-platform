import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { inFront } from '../../../tests/in-front'
import { openStudio } from '../../../tests/studio-world'

const link = (name = 'Report a problem or an idea') => screen.findByRole('link', { name })
const TEXT = 'What would you like to tell us?'

it('[V17] takes reports from every page, and says which one it was', async () => {
  const { user, changes } = openStudio('/projects/p1/places', { 'POST /api/reports': () => null })
  await user.click(await link())
  expect(await screen.findByText('/studio/projects/p1/places')).toBeVisible()
  await user.type(screen.getByRole('textbox', { name: TEXT }), 'It hangs')
  await user.click(screen.getByRole('button', { name: 'Send' }))
  expect(await screen.findByText('Thank you! Your report has arrived.')).toBeVisible()
  expect(changes()).toMatchObject([
    [
      'POST /api/reports',
      { text: 'It hangs', details: { page: '/studio/projects/p1/places', language: 'en' } },
    ],
  ])
  await user.click(await link('To your projects'))
  expect(await screen.findByRole('heading', { name: 'Your projects' })).toBeVisible()
})

it('[V17] takes reports from those who are not signed in, and never tells the secret of a link', async () => {
  const { user } = openStudio('/access#secret', {
    'GET /session': () => ({ person: null }),
    'POST /access': 404,
  })
  await user.click(await link())
  expect(await screen.findByText('/studio/access')).toBeVisible()
  expect(window.location.href).not.toContain('secret')
})

it.each(['/nowhere', '/projects/gone'])('[V17] takes reports where a page is missing: %s', async (path) => {
  openStudio(path, { 'GET /projects/gone': 404 })
  const links = await screen.findAllByRole('link', { name: 'Report a problem or an idea' })
  expect(links.at(0)).toHaveAttribute('href', `/studio/report?from=/studio${path}`)
})

it('[V1] asks before one leaves a report that is not sent', async () => {
  const { user } = openStudio('/report')
  await user.type(await screen.findByRole('textbox', { name: TEXT }), 'It hangs')
  await user.click(await link('To your projects'))
  await screen.findByRole('dialog', { name: 'Leave without saving?' })
  await user.click(inFront('Stay here'))
  expect(screen.getByRole('textbox', { name: TEXT })).toHaveValue('It hangs')
})
