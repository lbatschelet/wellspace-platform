import { screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { around, inFront } from '../../../tests/in-front'
import { AS_REVIEWER, NOON, openStudio, PROJECT, refusal } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const ADA = { id: 'me', name: 'Ada', email: 'ada@example.org', role: 'owner' }
const BO = { id: 'bo', name: 'Bo', email: 'bo@example.org', role: 'reviewer' }
const rowOf = async (name: string) => around(await screen.findByRole('cell', { name }), 'tr')

it('[V4] changes the role of somebody, and takes them out of the project', async () => {
  let people = [ADA, BO]
  const { user, changes } = openStudio('/projects/p1/people', {
    'GET /members': () => people,
    'PUT /members/bo': ({ body }) => {
      people = [ADA, { ...BO, ...(body as object) }]
      return people[1]
    },
    'DELETE /members/bo': () => {
      people = [ADA]
      return null
    },
  })
  const role = (await rowOf('Bo')).getByLabelText('Role of Bo')
  await user.selectOptions(role, 'owner')
  await waitFor(() => {
    expect(role).toHaveValue('owner')
  })
  const remove = (await rowOf('Bo')).getByRole('button', { name: 'Remove' })
  await user.click(remove)
  expect(screen.getByText('Take Bo out of this project?')).toBeVisible()
  await user.click(inFront('Cancel'))
  expect(screen.queryByRole('dialog')).toBeNull()
  await user.click(remove)
  await user.click(inFront('Remove'))
  await waitFor(() => {
    expect(screen.queryByRole('cell', { name: 'Bo' })).toBeNull()
  })
  expect(changes()).toEqual([
    ['PUT /projects/p1/members/bo', { role: 'owner' }],
    ['DELETE /projects/p1/members/bo', ''],
  ])
})

it('[V3] says why somebody cannot be removed', async () => {
  const { user } = openStudio('/projects/p1/people', {
    'DELETE /members/me': refusal('A project needs an owner.'),
  })
  await user.click((await rowOf('Ada')).getByRole('button', { name: 'Leave' }))
  await user.click(inFront('Leave'))
  expect(await screen.findByText('A project needs an owner.')).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V4] a project one has left is gone from the list', async () => {
  let left = false
  const { user } = openStudio('', {
    ...AS_REVIEWER,
    'GET /studio/projects': () => (left ? [] : [PROJECT]),
    'GET /members': () => [{ ...ADA, role: 'reviewer' }],
    'DELETE /members/me': () => {
      left = true
      return null
    },
  })
  await user.click(await screen.findByRole('link', { name: /Kühle Plätze/ }))
  await user.click(await screen.findByRole('link', { name: 'People' }))
  await user.click(await screen.findByRole('button', { name: 'Leave' }))
  expect(screen.getByText('Leave this project?')).toBeVisible()
  await user.click(inFront('Leave'))
  expect(await screen.findByText('No projects yet')).toBeVisible()
})

it('[V2] reviewers see who is there, and can only leave', async () => {
  const me = { ...ADA, role: 'reviewer' }
  openStudio('/projects/p1/people', { ...AS_REVIEWER, 'GET /members': () => [me, { ...BO, role: 'owner' }] })
  expect((await rowOf('Bo')).getByText('Owner')).toBeVisible()
  expect((await rowOf('Bo')).queryByRole('button')).toBeNull()
  expect((await rowOf('Ada')).getByRole('button', { name: 'Leave' })).toBeVisible()
  expect(screen.queryByRole('combobox', { name: /^Role/ })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Create link' })).toBeNull()
})

it('[V4] invites somebody, and withdraws the invitation', async () => {
  let open: object[] = []
  const { user, changes } = openStudio('/projects/p1/people', {
    'GET /projects/p1/invitations': () => open,
    'POST /projects/p1/invitations': () => {
      open = [{ id: 'i1', email: 'cy@example.org', role: 'owner', expires_at: NOON }]
      return { link: 'https://x.ch/abc', expires_at: NOON }
    },
    'DELETE /invitations/i1': () => {
      open = []
      return null
    },
  })
  await user.type(await screen.findByLabelText('Email'), 'cy@example.org')
  await user.selectOptions(screen.getByLabelText('Role'), 'owner')
  await user.click(button('Create link'))
  expect(await screen.findByText(/^cy@example.org as Owner, open until/)).toBeVisible()
  await user.click(button('Withdraw'))
  await waitFor(() => {
    expect(screen.queryByText(/^cy@example.org as Owner/)).toBeNull()
  })
  expect(changes()[0]).toEqual(['POST /projects/p1/invitations', { email: 'cy@example.org', role: 'owner' }])
})
