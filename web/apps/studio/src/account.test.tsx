import { act, screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { device, QUESTION } from '../../../tests/device'
import { around, nth } from '../../../tests/in-front'
import { NOON, openStudio, PERSON, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const FIRST = { id: 'k1', created_at: NOON, used_at: null }

it('[B13] lets people add a second passkey and remove the first', async () => {
  device('new')
  let passkeys: { id: string; created_at: string; used_at: string | null }[] = [FIRST]
  const { user, changes } = openStudio('', {
    'GET /passkeys': () => passkeys,
    'POST /passkeys/question': () => QUESTION,
    'POST /passkeys': () => {
      passkeys = [FIRST, { id: 'k2', created_at: NOON, used_at: NOON }]
      return null
    },
    'DELETE /passkeys/k1': () => {
      passkeys = passkeys.slice(1)
      return null
    },
  })
  await user.click(await screen.findByRole('link', { name: 'Ada' }))
  expect(await screen.findByText(/^Created 1 Jun 2027.*, not used since$/)).toBeVisible()
  expect(screen.getByText(/^Add a second passkey/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Remove' })).toBeNull()
  await user.click(button('Add a passkey'))
  expect(await screen.findByText(/^Created 1 Jun 2027.*, last used 1 Jun 2027/)).toBeVisible()
  expect(screen.queryByText(/^Add a second passkey/)).toBeNull()
  await user.click(nth(screen.getAllByRole('button', { name: 'Remove' }), 0))
  await waitFor(() => {
    expect(screen.queryByText(/not used since$/)).toBeNull()
  })
  expect(changes()).toEqual([
    ['POST /passkeys/question', ''],
    ['POST /passkeys', { answer: expect.objectContaining({ id: 'new' }) as unknown }],
    ['DELETE /passkeys/k1', ''],
  ])
})

it('[V3] says why a passkey could not be added or removed', async () => {
  device(new DOMException('Known.', 'InvalidStateError'))
  const { user } = openStudio('/account', {
    'GET /passkeys': () => [FIRST, { ...FIRST, id: 'k2' }],
    'POST /passkeys/question': () => QUESTION,
    'DELETE /passkeys/k1': refusal('Not this one.'),
  })
  await user.click(nth(await screen.findAllByRole('button', { name: 'Remove' }), 0))
  expect(await screen.findByText('Not this one.')).toBeVisible()
  await user.click(button('Add a passkey'))
  expect(await screen.findByText('There is already a passkey for this account here.')).toBeVisible()
})

const ADMINISTRATOR = { ...PERSON, is_administrator: true }
const BO = { ...PERSON, id: 'bo', name: 'Bo', email: 'bo@example.org' }

it('[B14] lets administrators make a new link, and switch an account off and on', async () => {
  let bo = BO
  const link = 'https://wellspace.ch/studio/access#abc'
  const { user, changes } = openStudio('', {
    'GET /session': () => ({ person: ADMINISTRATOR }),
    'GET /accounts': () => [ADMINISTRATOR, bo],
    'POST /accounts/bo/link': () => ({ link, expires_at: NOON }),
    'PUT /accounts/bo': ({ body }) => {
      bo = { ...bo, ...(body as object) }
      return null
    },
  })
  await user.click(await screen.findByRole('link', { name: 'See all accounts' }))
  const row = async () => around(await screen.findByRole('cell', { name: 'Bo' }), 'tr')
  await user.click((await row()).getByRole('button', { name: 'New link' }))
  const field = await screen.findByLabelText<HTMLInputElement>('Link for Bo')
  expect(field).toHaveValue(link)
  expect(screen.getByText(/It works once, until 1 Jun 2027/)).toBeVisible()
  act(() => {
    field.focus()
  })
  expect([field.selectionStart, field.selectionEnd]).toEqual([0, link.length])
  await user.click((await row()).getByRole('button', { name: 'Switch off' }))
  await user.click(await screen.findByRole('button', { name: 'Switch on' }))
  expect(await (await row()).findByRole('button', { name: 'Switch off' })).toBeVisible()
  // Nobody can lock themselves out.
  const own = around(screen.getByRole('cell', { name: 'Ada' }), 'tr')
  expect(own.queryByRole('button', { name: 'Switch off' })).toBeNull()
  expect(changes()).toEqual([
    ['POST /accounts/bo/link', ''],
    ['PUT /accounts/bo', { is_active: false }],
    ['PUT /accounts/bo', { is_active: true }],
  ])
})

it('[V3] says why an account could not be changed, and gives no link to one that is off', async () => {
  const { user } = openStudio('/accounts', {
    'GET /session': () => ({ person: ADMINISTRATOR }),
    'GET /accounts': () => [ADMINISTRATOR, { ...BO, is_active: false }],
    'PUT /accounts/bo': refusal('Not now.'),
    'POST /accounts/me/link': refusal('No link.'),
  })
  await user.click(await screen.findByRole('button', { name: 'Switch on' }))
  expect(await screen.findByText('Not now.')).toBeVisible()
  // Only the own account is on.
  await user.click(button('New link'))
  expect(await screen.findByText('No link.')).toBeVisible()
})
