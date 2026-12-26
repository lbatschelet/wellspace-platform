import { act, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { serve } from '../../../tests/server'
import { AS_REVIEWER, openStudio, PERSON, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const invited = { email: 'bo@example.org', project: 'Kühle Plätze', invited_by: 'Ada', has_account: false }

it('sends people who are not signed in to the door, and lets them in', async () => {
  let person: typeof PERSON | null = null
  const { user, changes } = openStudio('', {
    'GET /session': () => ({ person }),
    'POST /login': () => {
      person = PERSON
      return { person }
    },
  })
  await user.type(await screen.findByLabelText('Email'), 'ada@example.org')
  expect(button('Sign in')).toBeDisabled()
  await user.type(screen.getByLabelText('Password'), 'a long secret')
  await user.click(button('Sign in'))
  expect(await screen.findByRole('heading', { name: 'Your projects' })).toBeVisible()
  expect(window.location.pathname).toBe('/studio')
  expect(changes()).toEqual([['POST /login', { email: 'ada@example.org', password: 'a long secret' }]])
})

it.each([
  [refusal('The email or password is wrong.'), 'The email or password is wrong.'],
  [null, 'The server cannot be reached. Check your connection.'],
  [500, 'Something went wrong.'],
])('[V3] says why one cannot get in', async (reply, says) => {
  const { user } = openStudio('/login', { 'POST /login': reply })
  await user.type(await screen.findByLabelText('Email'), 'ada@example.org')
  await user.type(screen.getByLabelText('Password'), 'wrong{Enter}')
  expect(await screen.findByText(says)).toBeVisible()
  expect(screen.getByLabelText('Email')).toHaveValue('ada@example.org')
})

it('signs out', async () => {
  let person: typeof PERSON | null = PERSON
  const { user } = openStudio('', {
    'GET /session': () => ({ person }),
    'POST /logout': () => {
      person = null
      return null
    },
  })
  await user.click(await screen.findByRole('button', { name: 'Sign out' }))
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible()
})

it('lets an invited person choose a name and a password', async () => {
  const { user, changes } = openStudio('/invitation/secret', {
    'GET /invitations/secret': () => invited,
    'POST /invitations/secret': () => ({ person: PERSON }),
  })
  expect(await screen.findByRole('heading', { name: 'Join “Kühle Plätze”' })).toBeVisible()
  expect(screen.getByText(/Ada has invited bo@example.org.*Choose a password/)).toBeVisible()
  await user.type(screen.getByLabelText('New password, at least 12 characters'), 'a long secret')
  expect(button('Join')).toBeDisabled()
  await user.type(screen.getByLabelText('Your name'), 'Bo')
  await user.click(button('Join'))
  await screen.findByRole('heading', { name: 'Your projects' })
  expect(changes()).toEqual([['POST /invitations/secret', { name: 'Bo', password: 'a long secret' }]])
})

it('asks somebody with an account only for the password', async () => {
  const { user } = openStudio('/invitation/secret', {
    'GET /invitations/secret': () => ({ ...invited, project: null, invited_by: null, has_account: true }),
    'POST /invitations/secret': refusal('This password is not right.'),
  })
  expect(await screen.findByRole('heading', { name: 'Welcome to Wellspace' })).toBeVisible()
  expect(screen.getByText(/Wellspace has invited .* Enter your password/)).toBeVisible()
  await user.type(screen.getByLabelText('Password'), 'x')
  await user.click(button('Join'))
  expect(await screen.findByText('This password is not right.')).toBeVisible()
})

it('[V3] says that an invitation is over', async () => {
  openStudio('/invitation/old')
  expect(await screen.findByRole('heading', { name: 'This invitation is no longer valid' })).toBeVisible()
})

it('[V3] says that a page does not exist, or why it cannot be shown', async () => {
  const quiet = vi.spyOn(console, 'error').mockReturnValue()
  const first = openStudio('/nowhere')
  expect(await screen.findByText('This page does not exist')).toBeVisible()
  first.view.unmount()
  const second = openStudio('/projects/unknown')
  expect(await screen.findByText('This page does not exist')).toBeVisible()
  second.view.unmount()
  openStudio('/projects/p1', { 'GET /projects/p1/surveys': null })
  expect(await screen.findByText('This page cannot be shown')).toBeVisible()
  expect(screen.getByText('The server cannot be reached. Check your connection.')).toBeVisible()
  quiet.mockRestore()
})

it('leads through the pages of a project', async () => {
  const { user } = openStudio('/projects/p1', AS_REVIEWER)
  const link = (name: string) => screen.getByRole('link', { name })
  await screen.findByRole('heading', { name: 'Surveys' })
  expect(link('Surveys')).toHaveAttribute('aria-current', 'page')
  await user.click(link('Changes'))
  await screen.findByRole('heading', { name: 'Changes' })
  expect(link('Changes')).toHaveAttribute('aria-current', 'page')
  expect(link('Surveys')).not.toHaveAttribute('aria-current')
})

it('speaks another language after loading the page again', async () => {
  const reload = vi.spyOn(window.history, 'go').mockReturnValue()
  const { user } = openStudio('/login')
  await user.selectOptions(await screen.findByLabelText('Language of the studio'), 'de')
  await waitFor(() => {
    expect(reload).toHaveBeenCalledWith(0)
  })
  expect(Object.values(localStorage)).toContain('de')
  await user.selectOptions(screen.getByLabelText('Language of the studio'), 'en')
})

it('starts in the language of the person, on a page that has room for it, also after a short pause of the server', async () => {
  window.history.replaceState(null, '', '/studio')
  document.body.innerHTML = ''
  await import('./main')
  expect(document.documentElement.lang).toBe('en')
  expect(document.body).toBeEmptyDOMElement()
  document.body.innerHTML = '<div id="app"></div>'
  vi.resetModules()
  const asked = serve({ 'GET /session': null })
  await act(() => import('./main'))
  serve({ 'GET /session': () => ({ person: null }) })
  // Reads again by itself, since the server could not be reached.
  expect(await screen.findByRole('button', { name: 'Sign in' }, { timeout: 5000 })).toBeVisible()
  expect(asked).toHaveLength(1)
})
