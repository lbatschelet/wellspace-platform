import type { StudioSurvey } from '@wellspace/api'
import { screen, waitFor, within } from '@testing-library/react'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { expect, it } from 'vitest'

import { inFront } from '../../../../tests/in-front'
import { later } from '../../../../tests/later'
import type { Reply } from '../../../../tests/server'
import { AS_REVIEWER, openStudio, PUBLISHED, refusal, SURVEY } from '../../../../tests/studio-world'
import { withQuestion } from './document'

const button = (name: string) => screen.getByRole('button', { name })
const title = () => screen.getByLabelText('Title (de)')

/** A server that keeps the survey and counts its versions, as the real one does. */
function keeping(start: Partial<StudioSurvey> = {}): {
  replies: Record<string, Reply>
  now: () => StudioSurvey
} {
  let survey: StudioSurvey = { ...SURVEY, ...start }
  const change = (changes: Partial<StudioSurvey>) => (survey = { ...survey, ...changes })
  const sent = (body: unknown) =>
    body as { revision: number; document: StudioSurvey['document']; open: boolean }
  const replies: Record<string, Reply> = {
    'GET /surveys/s1': () => structuredClone(survey),
    'PUT /draft': ({ body }) =>
      sent(body).revision === survey.revision
        ? change({ document: sent(body).document, revision: survey.revision + 1 })
        : refusal('Somebody else has saved meanwhile.', 'made_up', 409),
    'POST /publish': () =>
      change({ published: [{ ...PUBLISHED, number: survey.published.length + 1 }], open: true }),
    'PUT /open': ({ body }) => change({ open: sent(body).open }),
  }
  return { replies, now: () => survey }
}

async function editing(start?: Partial<StudioSurvey>, more: Record<string, Reply> = {}) {
  const { now, replies } = keeping(start)
  const studio = openStudio('/projects/p1/surveys/s1/edit', { ...replies, ...more })
  await screen.findByLabelText('Title (de)')
  return { ...studio, now }
}

it('saves what was written', async () => {
  const { user, now } = await editing()
  expect(screen.getByText('Everything is saved.')).toBeVisible()
  expect(button('Save')).toBeDisabled()
  await user.type(title(), ' 2027')
  expect(screen.getByRole('heading', { name: 'Hitze 2027' })).toBeVisible()
  await user.click(button('Save'))
  expect(await screen.findByText('Everything is saved.')).toBeVisible()
  expect(now()).toMatchObject({ revision: 4, document: { title: { de: 'Hitze 2027' } } })
})

it('[V1] keeps what is written while it saves', async () => {
  const answer = later<StudioSurvey>()
  const { user } = await editing({}, { 'PUT /draft': () => answer.promise })
  await user.type(title(), ' A')
  await user.click(button('Save'))
  await user.type(title(), 'B')
  answer.resolve({ ...SURVEY, revision: 4, document: { ...SURVEY.document, title: { de: 'Hitze A' } } })
  await waitFor(() => {
    expect(button('Save')).toBeEnabled()
  })
  expect(title()).toHaveValue('Hitze AB')
  expect(screen.getByText('You have unsaved changes.')).toBeVisible()
})

it('[V1] asks before one leaves a page with changes', async () => {
  const { user } = await editing()
  const leave = () => new Event('beforeunload', { cancelable: true })
  expect(window.dispatchEvent(leave())).toBe(true)
  await user.type(title(), '!')
  expect(window.dispatchEvent(leave())).toBe(false)
  await user.click(screen.getByRole('link', { name: 'Changes' }))
  await user.click(inFront('Stay here'))
  expect(title()).toHaveValue('Hitze!')
  await user.click(screen.getByRole('link', { name: 'Changes' }))
  await user.click(button('Leave without saving'))
  expect(await screen.findByRole('heading', { name: 'Changes' })).toBeVisible()
  // React shows the new page first and clears up after the old one a moment later.
  await waitFor(() => {
    expect(window.dispatchEvent(leave())).toBe(true)
  })
})

it('[V1] overwrites nobody, and leaves the choice', async () => {
  const theirs = { ...SURVEY, revision: 9, document: { ...SURVEY.document, title: { de: 'Ihre' } } }
  let other = false
  const { user } = await editing(
    {},
    { 'GET /surveys/s1': () => (other ? theirs : SURVEY), 'PUT /draft': refusal('Meanwhile.', 'x', 409) },
  )
  await user.type(title(), ' meine')
  await user.click(button('Save'))
  expect(await screen.findByText('Meanwhile.')).toBeVisible()
  expect(title()).toHaveValue('Hitze meine')
  other = true
  await user.click(button('Discard my changes and load the other version'))
  await waitFor(() => {
    expect(title()).toHaveValue('Ihre')
  })
  expect(screen.queryByText('Meanwhile.')).toBeNull()
  expect(screen.queryByRole('button', { name: /^Discard/ })).toBeNull()
})

it('[V4] takes what somebody else has saved if nothing was written here', async () => {
  let title_ = 'Hitze'
  let revision = 3
  const { user } = await editing(
    {},
    {
      'GET /surveys/s1': () => ({
        ...SURVEY,
        revision,
        document: { ...SURVEY.document, title: { de: title_ } },
      }),
      'GET /projects/p1/surveys': () => [{ ...SURVEY, title: {}, answers: 0, waiting: 0, published: 0 }],
      'PUT /projects/p1': () => null,
    },
  )
  title_ = 'Neu'
  revision = 4
  // Changing the project makes the studio read everything again.
  await user.click(screen.getByRole('link', { name: 'Settings' }))
  await user.click(await screen.findByRole('switch'))
  await user.click(screen.getByRole('link', { name: 'Surveys' }))
  await user.click(await screen.findByRole('link', { name: 'Edit survey' }))
  expect(await screen.findByDisplayValue('Neu')).toBeVisible()
})

it('publishes what is on the screen, and closes and opens the survey', async () => {
  const { user, changes } = await editing()
  expect(screen.getByText('Nobody can see this survey yet.')).toBeVisible()
  expect(screen.queryByText(/^Before you can publish/)).toBeNull()
  expect(screen.queryByRole('link', { name: 'Open survey' })).toBeNull()
  await user.type(title(), '!')
  await user.click(button('Publish'))
  expect(await screen.findByText(/^Participants see version 1, published/)).toBeVisible()
  expect(screen.getByText('Everything is saved.')).toBeVisible()
  expect(button('Publish')).toBeDisabled()
  expect(screen.getByRole('link', { name: 'Open survey' })).toHaveAttribute('href', '/s/hitze-1a2b')
  expect(changes().map(([what]) => what)).toEqual([
    'PUT /projects/p1/surveys/s1/draft',
    'POST /projects/p1/surveys/s1/publish',
  ])
  expect(changes()[1]?.[1]).toEqual({ revision: 4 })
  await user.click(button('Close the survey'))
  await user.click(await screen.findByRole('button', { name: 'Open it again' }))
  expect(await screen.findByRole('button', { name: 'Close the survey' })).toBeVisible()
  await user.type(title(), '!')
  expect(screen.getByText(/Your later changes are not visible to them yet/)).toBeVisible()
})

it('[V3] says what is missing before one can publish', async () => {
  const problems = [{ code: 'no_place', message: 'Choose a place.', where: 'place' }]
  const { user } = await editing({}, { 'GET /problems': () => ({ problems }) })
  expect((await screen.findByText(/Choose a place\./)).textContent).toBe('Place: Choose a place.')
  expect(button('Publish')).toBeDisabled()
  // The list is about the saved version.
  await user.type(title(), '!')
  expect(screen.queryByText(/Choose a place\./)).toBeNull()
  expect(button('Publish')).toBeEnabled()
})

it('[V14] leads to where something is missing', async () => {
  const missing = (language: string, where: string) => ({
    ...{ code: 'text_missing', message: `The text is missing in “${language}”.` },
    where: `${where}.${language}`,
  })
  const problems = [
    missing('fr', 'questions.mood.label'),
    missing('fr', 'questions.mood.low'),
    { code: 'place_missing', message: 'Choose a place.', where: 'place' },
    { code: 'words_missing', message: '3 app texts are missing.', where: 'words.fr' },
  ]
  const mood = QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' })
  const document = withQuestion({ ...SURVEY.document, languages: ['de', 'fr'] }, mood)
  const { user } = await editing({ document }, { 'GET /problems': () => ({ problems }) })

  await user.click(await screen.findByRole('button', { name: 'Place' }))
  expect(screen.getByRole('radio', { name: 'Place and display' })).toBeChecked()
  expect(screen.queryByLabelText('Title (de)')).toBeNull()

  await user.click(button('Stimmung'))
  expect(screen.getByRole('radio', { name: 'Questions' })).toBeChecked()
  expect(within(screen.getByRole('dialog')).getByLabelText('Question (fr)')).toBeVisible()
  await user.click(button('Done'))
  expect(screen.queryByRole('dialog')).toBeNull()

  // What is no text leaves the language as it is.
  await user.click(button('Place'))
  expect(screen.getByLabelText('Language you are writing in')).toHaveValue('fr')

  // Beside the one in the navigation.
  const links = screen.getAllByRole('link', { name: 'App texts' })
  expect(links).toHaveLength(2)
  expect(links[1]).toHaveAttribute('href', '/studio/projects/p1/texts')
})

it('[V2] lets reviewers look at every part and change none', async () => {
  const { user } = await editing({ document: { ...SURVEY.document, title: {} } }, AS_REVIEWER)
  expect(screen.getByRole('heading', { name: 'hitze-1a2b' })).toBeVisible()
  expect(screen.getByText(/^You are a reviewer/)).toBeVisible()
  expect(title()).toBeDisabled()
  for (const name of ['Save', 'Publish']) expect(screen.queryByRole('button', { name })).toBeNull()
  await user.click(screen.getByRole('radio', { name: 'Questions' }))
  expect(await screen.findByText('No questions yet')).toBeVisible()
})
