import { File } from 'node:buffer'

import type { SurveyDocument } from '@wellspace/api'
import { screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { nth } from '../../../../tests/in-front'
import { later } from '../../../../tests/later'
import { type Reply, sendForms } from '../../../../tests/server'
import { AS_REVIEWER, openStudio, refusal, SURVEY } from '../../../../tests/studio-world'

type Logos = SurveyDocument['logos']
const button = (name: string) => screen.getByRole('button', { name })
const picture = (id: string, state = 'ready') => ({ id, state, url: `/pictures/${id}` })
const FILE = new File(['logo'], 'logo.png', { type: 'image/png' })
const PREPARING = 'The picture is being prepared.'
const UPLOADING = 'The picture is being uploaded.'

async function editing(logos: Logos = [], replies: Record<string, Reply> = {}) {
  await sendForms()
  let current = { ...SURVEY, document: { ...SURVEY.document, logos } }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    // The first name that fits counts.
    ...replies,
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) =>
      (current = { ...current, ...(body as object), revision: current.revision + 1 }),
    'POST /pictures': () => picture('a', 'arrived'),
    'GET /pictures/.*': ({ path }) => picture(path.slice(-1)),
    ...replies,
  })
  await screen.findByRole('heading', { name: 'Logos' })
  return {
    ...studio,
    choose: () => studio.user.upload(screen.getByLabelText('Add a logo'), FILE as never),
    saved: async () => {
      await studio.user.click(button('Save'))
      await screen.findByText('Everything is saved.')
      return current.document.logos
    },
  }
}

it('adds a logo and shows it once it was cleaned', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let state = 'arrived'
  const { asked, choose, user, saved } = await editing([], {
    'GET /pictures/a': () => picture('a', state),
  })
  await choose()
  expect(await screen.findByText(PREPARING)).toBeVisible()
  const sent = asked.find(({ method }) => method === 'POST')
  expect(sent?.path).toBe('/api/studio/projects/p1/pictures')
  expect(sent?.body).toContain('name="file"; filename="logo.png"')
  expect(screen.queryByRole('img', { name: 'Logo' })).toBeNull()
  state = 'ready'
  await vi.advanceTimersByTimeAsync(1000)
  expect(await screen.findByRole('img', { name: 'Logo' })).toHaveAttribute('src', '/pictures/a')
  const looked = () => asked.filter(({ path }) => path.endsWith('/pictures/a')).length
  const before = looked()
  await vi.advanceTimersByTimeAsync(3000)
  expect(looked()).toBe(before)
  vi.useRealTimers()
  await user.type(screen.getByLabelText('Name of logo 1 (de)'), 'Uni')
  expect(screen.getByRole('img', { name: 'Uni' })).toBeVisible()
  expect(await saved()).toEqual([{ picture: 'a', name: { de: 'Uni' } }])
})

it('changes and removes one logo, and only that one', async () => {
  const logos = ['a', 'b', 'c'].map((id) => ({ picture: id, name: { de: id } }))
  const { user, saved } = await editing(logos)
  expect(await screen.findByRole('img', { name: 'c' })).toHaveAttribute('src', '/pictures/c')
  expect(screen.getByRole('img', { name: 'a' })).toHaveAttribute('src', '/pictures/a')
  await user.type(screen.getByLabelText('Name of logo 2 (de)'), '!')
  await user.click(button('Remove logo 1'))
  expect(await saved()).toEqual([{ picture: 'b', name: { de: 'b!' } }, nth(logos, 2)])
})

it('[V3] says what is wrong with a picture', async () => {
  const { choose } = await editing([{ picture: 'b', name: {} }], {
    'POST /pictures': refusal('The file must not be larger than 20 MB.'),
    'GET /pictures/b': () => picture('b', 'unreadable'),
  })
  expect(await screen.findByText(/could not be read. Choose a JPEG/)).toBeVisible()
  await choose()
  expect(await screen.findByText('The file must not be larger than 20 MB.')).toBeVisible()
  expect(screen.getByLabelText('Add a logo')).toBeEnabled()
})

it('[V3] says so if a picture is gone', async () => {
  await editing([{ picture: 'b', name: {} }], { 'GET /pictures/b': refusal('This does not exist.') })
  expect(await screen.findByText('This does not exist.')).toBeVisible()
})

it('[V1] leaves alone what was written elsewhere while a picture was on its way', async () => {
  const answer = later()
  const { choose, user, saved } = await editing([], { 'POST /pictures': () => answer.promise })
  await choose()
  expect(screen.getByText(UPLOADING)).toBeVisible()
  expect(screen.queryByLabelText('Add a logo')).toBeNull()
  await user.click(screen.getByRole('radio', { name: 'Place and display' }))
  await user.selectOptions(screen.getByLabelText('Where people leave their answers'), 'place-1')
  answer.resolve(picture('a'))
  await waitFor(() => {
    expect(screen.getByLabelText('Where people leave their answers')).toHaveValue('place-1')
  })
  expect(await saved()).toEqual([])
  expect(screen.getByLabelText('Where people leave their answers')).toHaveValue('place-1')
})

it('has room for twelve logos', async () => {
  const many = (count: number) =>
    Array.from({ length: count }, (_, index) => ({ picture: `${index}`, name: {} }))
  const { choose } = await editing(many(11))
  expect(screen.queryByText(/There is room/)).toBeNull()
  await choose()
  expect(await screen.findByText('There is room for 12 logos.')).toBeVisible()
  expect(screen.queryByLabelText('Add a logo')).toBeNull()
})

it('[V2] lets reviewers see the logos, and not add any', async () => {
  await editing([{ picture: 'b', name: { de: 'Stadt' } }], AS_REVIEWER)
  expect(await screen.findByRole('img', { name: 'Stadt' })).toBeVisible()
  expect(button('Remove logo 1')).toBeDisabled()
  expect(screen.queryByLabelText('Add a logo')).toBeNull()
})
