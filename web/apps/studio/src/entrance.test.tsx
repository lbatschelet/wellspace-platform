import { act, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { signIn } from './passkeys'
import { cancelled, device, QUESTION } from '../../../tests/device'
import { type Reply, serve } from '../../../tests/server'
import { AS_REVIEWER, openStudio, PERSON, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const SIGN_IN = 'Sign in with a passkey'
const invited = { email: 'bo@example.org', project: 'Kühle Plätze', invited_by: 'Ada', has_account: false }
const answer = (id: string) => expect.objectContaining({ id }) as unknown

/** A server that knows nobody until a passkey answered its question. */
function strangers(): Record<string, Reply> {
  let person: typeof PERSON | null = null
  const enter = () => ({ person: (person = PERSON) })
  return {
    'GET /session': () => ({ person }),
    'POST /question': () => QUESTION,
    ...{ 'POST /login': enter, 'POST /newcomer': enter, 'POST /access/passkey': enter },
  }
}

it('[B13] sends people who are not signed in to the door, and lets them in with a passkey', async () => {
  const { get } = device('mine')
  const { user, changes } = openStudio('', strangers())
  await user.click(await screen.findByRole('button', { name: SIGN_IN }))
  expect(await screen.findByRole('heading', { name: 'Your projects' })).toBeVisible()
  expect(window.location.pathname).toBe('/studio')
  expect(get).toHaveBeenCalledOnce()
  expect(changes()).toEqual([
    ['POST /login/question', ''],
    ['POST /login', { answer: answer('mine') }],
  ])
})

it.each([
  [refusal('This passkey does not open an account here.'), 'This passkey does not open an account here.'],
  [null, 'The server cannot be reached. Check your connection.'],
  [500, 'Something went wrong.'],
])('[V3] says why one cannot get in', async (reply, says) => {
  device('unknown')
  const { user } = openStudio('/login', { 'POST /login': reply, 'POST /question': () => QUESTION })
  await user.click(await screen.findByRole('button', { name: SIGN_IN }))
  expect(await screen.findByText(says)).toBeVisible()
  expect(button(SIGN_IN)).toBeEnabled()
})

it('[V3] says what to do if the device gives no passkey, or the browser knows none', async () => {
  vi.stubGlobal('PublicKeyCredential', undefined)
  const { user, changes } = openStudio('/login', { 'POST /question': () => QUESTION })
  await user.click(await screen.findByRole('button', { name: SIGN_IN }))
  expect(await screen.findByText(/^This browser cannot use passkeys/)).toBeVisible()
  device(cancelled())
  await user.click(button(SIGN_IN))
  expect(await screen.findByText('No passkey was confirmed. Please try again.')).toBeVisible()
  expect(changes().map(([what]) => what)).not.toContain('POST /login')
  // For whoever looks for the reason.
  await expect(signIn()).rejects.toMatchObject({ cause: { name: 'NotAllowedError' } })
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
  expect(await screen.findByRole('button', { name: SIGN_IN })).toBeVisible()
})

it('lets an invited person choose a name and create a passkey', async () => {
  const { create } = device('new')
  const { user, asked, changes } = openStudio('/invitation#secret', {
    ...strangers(),
    'POST /invitation': () => invited,
  })
  expect(await screen.findByRole('heading', { name: 'Join “Kühle Plätze”' })).toBeVisible()
  expect(screen.getByText('Ada has invited bo@example.org.')).toBeVisible()
  // The cookie that protects a request has to be there before the first one.
  expect(asked[0]?.path).toBe('/api/studio/session')
  await user.type(screen.getByLabelText('Your name'), ' ')
  expect(button('Create passkey and join')).toBeDisabled()
  // The browser itself must not send the form: that would load the page again.
  let stopped = false
  document.addEventListener('submit', (event) => (stopped = event.defaultPrevented), { once: true })
  await user.type(screen.getByLabelText('Your name'), 'Bo{Enter}')
  expect(stopped).toBe(true)
  await screen.findByRole('heading', { name: 'Your projects' })
  expect(window.location.hash).toBe('')
  expect(create).toHaveBeenCalledOnce()
  expect(changes()).toEqual([
    ['POST /invitation', { secret: 'secret' }],
    ['POST /invitation/question', { secret: 'secret', name: ' Bo' }],
    ['POST /invitation/newcomer', { secret: 'secret', name: ' Bo', answer: answer('new') }],
  ])
})

it('asks somebody with an account to sign in first', async () => {
  const { get } = device('mine')
  const { user, changes } = openStudio('/invitation#secret', {
    ...strangers(),
    'POST /invitation': () => ({ ...invited, project: null, invited_by: null, has_account: true }),
    'POST /member': refusal('This invitation is for “bo@example.org”.'),
  })
  expect(await screen.findByRole('heading', { name: 'Welcome to Wellspace' })).toBeVisible()
  expect(screen.getByText('Wellspace has invited bo@example.org.')).toBeVisible()
  expect(screen.getByText('You already have an account. Sign in to join.')).toBeVisible()
  await user.click(button(SIGN_IN))
  expect(await screen.findByText('This invitation is for “bo@example.org”.')).toBeVisible()
  expect(get).toHaveBeenCalledOnce()
  expect(changes().at(-1)).toEqual(['POST /invitation/member', { secret: 'secret' }])
})

it('asks somebody who is signed in for nothing more', async () => {
  const { user, changes } = openStudio('/invitation#secret', {
    'POST /invitation': () => ({ ...invited, email: PERSON.email, has_account: true }),
    'POST /member': () => ({ person: PERSON }),
  })
  await user.click(await screen.findByRole('button', { name: 'Join' }))
  await screen.findByRole('heading', { name: 'Your projects' })
  expect(changes().map(([what]) => what)).toEqual(['POST /invitation', 'POST /invitation/member'])
})

it('[B14] lets somebody who lost their passkey in again with a link', async () => {
  device('new')
  const { user, changes } = openStudio('/access#secret', { ...strangers(), 'POST /access': () => PERSON })
  const pages = window.history.length
  expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeVisible()
  await user.click(button('Create passkey'))
  await screen.findByRole('heading', { name: 'Your projects' })
  expect(changes()).toEqual([
    ['POST /access', { secret: 'secret' }],
    ['POST /access/question', { secret: 'secret' }],
    ['POST /access/passkey', { secret: 'secret', answer: answer('new') }],
  ])
  // Going back does not lead to the used link.
  expect(window.history.length).toBe(pages)
})

it('looks at another link that is opened in the same window', async () => {
  openStudio('/access#first', {
    'POST /access': ({ body }) => ({ ...PERSON, name: (body as { secret: string }).secret }),
  })
  expect(await screen.findByRole('heading', { name: 'Welcome, first' })).toBeVisible()
  act(() => {
    window.location.hash = '#second'
  })
  expect(await screen.findByRole('heading', { name: 'Welcome, second' })).toBeVisible()
})

it.each([
  ['/invitation#old', 'This invitation is no longer valid'],
  ['/access#old', 'This link is no longer valid'],
])('[V3] says that a link is over', async (link, says) => {
  openStudio(link)
  // Not before it is known.
  expect(screen.queryByRole('heading')).toBeNull()
  expect(await screen.findByRole('heading', { name: says })).toBeVisible()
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
  expect(await screen.findByRole('button', { name: SIGN_IN }, { timeout: 5000 })).toBeVisible()
  expect(asked).toHaveLength(1)
})
