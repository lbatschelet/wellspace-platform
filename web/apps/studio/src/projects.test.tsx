import { screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { around, inFront } from '../../../tests/in-front'
import { AS_REVIEWER, NOON, openStudio, PERSON, PROJECT, refusal, SURVEY } from '../../../tests/studio-world'

const button = (name: string) => screen.getByRole('button', { name })
const heading = (name: string) => screen.findByRole('heading', { name })

const ISSUED = { link: 'https://wellspace.ch/studio/invitation#abc', expires_at: NOON }

it('[V1] [V4] shows a new project at once, and keeps the name if it could not be created', async () => {
  let refused = true
  const { user, changes } = openStudio('', {
    'GET /studio/projects': () => [],
    'POST /studio/projects': (asked) => (refused ? refusal('Try later.') : { ...PROJECT, asked }),
  })
  expect(await screen.findByText(/Create the first one below/)).toBeVisible()
  await user.type(screen.getByLabelText('Name'), 'Kühle Plätze{Enter}')
  expect(await screen.findByText('Try later.')).toBeVisible()
  expect(screen.getByLabelText('Name')).toHaveValue('Kühle Plätze')
  refused = false
  await user.click(button('Create project'))
  expect(await heading('Surveys')).toBeVisible()
  expect(changes().at(-1)).toEqual(['POST /projects', { name: 'Kühle Plätze' }])
})

it('[V2] tells people without a project how to get to one', async () => {
  openStudio('', {
    'GET /session': () => ({ person: { ...PERSON, can_create_projects: false } }),
    'GET /studio/projects': () => [],
  })
  expect(await screen.findByText(/Once someone invites you/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Create project' })).toBeNull()
})

it('[V4] moves a deleted project to the deleted ones, and back', async () => {
  let deleted = false
  const { user, changes } = openStudio('', {
    'GET /studio/projects': () => (deleted ? [] : [{ ...PROJECT, role: 'reviewer' }]),
    'GET /deleted-projects': () => (deleted ? [{ id: 'p1', name: PROJECT.name, deleted_at: NOON }] : []),
    'DELETE /projects/p1': () => {
      deleted = true
      return null
    },
    'POST /deleted-projects/p1/restore': () => {
      deleted = false
      return PROJECT
    },
  })
  await user.click(await screen.findByRole('link', { name: /Kühle Plätze/ }))
  await user.click(await screen.findByRole('link', { name: 'Settings' }))
  await heading('Settings')
  await user.click(button('Delete project'))
  await user.click(inFront('Cancel'))
  expect(changes()).toEqual([])
  await user.click(button('Delete project'))
  await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete project' }))
  expect(await screen.findByText(/^Kühle Plätze, deleted/)).toBeVisible()
  expect(screen.queryByRole('link', { name: /Kühle Plätze/ })).toBeNull()
  await user.click(button('Bring back'))
  expect(await screen.findByRole('link', { name: /Kühle Plätze/ })).toBeVisible()
  expect(screen.queryByText(/^Kühle Plätze, deleted/)).toBeNull()
})

it('[V3] says why a project could not be deleted', async () => {
  const { user } = openStudio('/projects/p1/settings', { 'DELETE /projects/p1': 503 })
  await user.click(await screen.findByRole('button', { name: 'Delete project' }))
  await user.click(inFront('Delete project'))
  expect(await screen.findByText('Something went wrong.')).toBeVisible()
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('[V4] renames a project everywhere, and forgets a slanted beginning that no longer fits', async () => {
  let project = PROJECT
  const { user, changes } = openStudio('/projects/p1/settings', {
    'GET /projects/p1': () => project,
    'PUT /projects/p1': ({ body }) => (project = { ...project, ...(body as object) }),
  })
  const name = around(await heading('Project'), 'section').getByLabelText('Name')
  expect(button('Rename')).toBeDisabled()
  await user.type(name, ' 2027')
  await user.click(button('Rename'))
  await screen.findByRole('navigation', { name: 'Kühle Plätze 2027' })
  await user.clear(screen.getByLabelText('Name'))
  await user.type(screen.getByLabelText('Name'), 'Hitze{Enter}')
  await screen.findByRole('navigation', { name: 'Hitze' })
  expect(changes().map(([, body]) => (body as typeof PROJECT).look.slanted)).toEqual(['Kühle', ''])
})

it('changes who may download, and how the project looks', async () => {
  let project = PROJECT
  const { user, changes } = openStudio('/projects/p1/settings', {
    'GET /projects/p1': () => project,
    'PUT /projects/p1': ({ body }) => (project = { ...project, ...(body as object) }),
  })
  await user.click(await screen.findByRole('switch', { name: 'Reviewers may download the answers' }))
  await waitFor(() => {
    expect(screen.getByRole('switch')).toBeChecked()
  })
  expect(button('Use these colours')).toBeDisabled()
  await user.click(screen.getByRole('radio', { name: 'Uncomfortable' }))
  await user.click(screen.getByRole('radio', { name: 'Plum' }))
  await user.click(button('Use these colours'))
  await waitFor(() => {
    expect(button('Use these colours')).toBeDisabled()
  })
  await user.clear(screen.getByLabelText('Beginning of the name to slant, or empty'))
  await user.click(button('Use'))
  await waitFor(() => {
    expect(changes()).toHaveLength(3)
  })
  const looks = changes().map(([, body]) => (body as typeof PROJECT).look)
  expect(looks[1]).toMatchObject({ slanted: 'Kühle' })
  expect(looks[1]?.field).not.toBe(PROJECT.look.field)
  expect(looks[2]).toMatchObject({ slanted: '', field: looks[1]?.field })
})

it('[V2] keeps the settings from reviewers', async () => {
  openStudio('/projects/p1/settings', AS_REVIEWER)
  expect(await screen.findByText('Only owners can change the settings of this project.')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Delete project' })).toBeNull()
})

it('lists who did what, page by page', async () => {
  const { user } = openStudio('/projects/p1/changes', {
    'GET /changes': ({ query }) => ({
      total: 60,
      items: [
        { at: NOON, person: 'Ada', action: 'survey.published', subject: `from ${query.offset}`, details: {} },
      ],
    }),
  })
  expect(await screen.findByRole('cell', { name: 'Survey published' })).toBeVisible()
  expect(screen.getByText('1–50 of 60')).toBeVisible()
  expect(button('Newer')).toBeDisabled()
  await user.click(button('Older'))
  expect(await screen.findByRole('cell', { name: 'from 50' })).toBeVisible()
  expect(screen.getByText('51–60 of 60')).toBeVisible()
  expect(button('Older')).toBeDisabled()
  await user.click(button('Newer'))
  expect(await screen.findByRole('cell', { name: 'from 0' })).toBeVisible()
})

it('tells why and how often something was done', async () => {
  const change = { at: NOON, person: 'Ada', subject: 'hitze' }
  openStudio('/projects/p1/changes', {
    'GET /changes': () => ({
      total: 3,
      items: [
        { ...change, action: 'answers.set_aside', details: { answers: ['a1', 'a2'], reason: 'Test' } },
        { ...change, action: 'survey.published', details: { version: 4, reason: 7 } },
        { ...change, action: 'survey.closed', details: {} },
      ],
    }),
  })
  expect(await screen.findByText('2 answers · Test')).toBeVisible()
  expect(screen.getByText('Version 4')).toBeVisible()
  const closed = around(screen.getByRole('cell', { name: 'Survey closed' }), 'tr')
  const cell = closed.getByRole('cell', { name: 'hitze' })
  expect(cell).toHaveTextContent(/^hitze$/)
  expect(cell.children).toHaveLength(0)
})

it('creates a survey with an address of its own', async () => {
  const { user, changes } = openStudio('/projects/p1', {
    'POST /projects/p1/surveys': () => SURVEY,
  })
  expect(await screen.findByText('Give the first one a title to begin.')).toBeVisible()
  await user.type(screen.getByLabelText('Title'), 'Hitze & Schatten{Enter}')
  expect(await screen.findByRole('link', { name: 'See answers' })).toBeVisible()
  expect(window.location.pathname).toBe('/studio/projects/p1/surveys/s1/edit')
  expect(changes()[0]?.[1]).toMatchObject({
    key: expect.stringMatching(/^hitze-schatten-[0-9a-f]{4}$/) as string,
    document: { title: { de: 'Hitze & Schatten' } },
  })
})

it('[V2] shows reviewers the surveys and their state', async () => {
  const survey = { id: 's1', key: 'a', title: {}, answers: 5, waiting: 0, open: true, published: 0 }
  openStudio('/projects/p1', {
    ...AS_REVIEWER,
    'GET /surveys': () => [
      survey,
      { ...survey, id: 's2', title: { de: 'B' }, published: 1, waiting: 2 },
      { ...survey, id: 's3', title: { de: 'C' }, published: 2, open: false },
    ],
  })
  const card = async (name: string) => around(await heading(name), 'section')
  expect((await card('a')).getByText('Draft')).toBeVisible()
  expect((await card('a')).getByText('5 answers')).toBeVisible()
  expect((await card('B')).getByText('Open')).toBeVisible()
  expect((await card('B')).getByText('5 answers, 2 waiting for approval')).toBeVisible()
  expect((await card('C')).getByText('Closed')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Create survey' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Copy survey' })).toBeNull()
})

it('[V15] copies a survey with everything in it, and opens the copy', async () => {
  const summary = {
    ...{ id: 's1', key: 'a', title: { de: 'Hitze' }, published: 0, open: true },
    ...{ answers: 0, waiting: 0 },
  }
  const copy = { ...SURVEY, id: 's2' }
  const { user, changes } = openStudio('/projects/p1', {
    'GET /projects/p1/surveys': () => [summary],
    'POST /projects/p1/surveys': () => copy,
    'GET /surveys/s2': () => copy,
  })
  await user.click(await screen.findByRole('button', { name: 'Copy survey' }))
  expect(await screen.findByLabelText('Title (de)')).toBeVisible()
  expect(changes()).toEqual([
    [
      'POST /projects/p1/surveys',
      {
        key: expect.stringMatching(/^hitze-copy-[0-9a-f]{4}$/) as string,
        document: { ...SURVEY.document, title: { de: 'Hitze (copy)' } },
      },
    ],
  ])
})

it('[V2] tells reviewers that there is no survey yet', async () => {
  openStudio('/projects/p1', AS_REVIEWER)
  expect(await screen.findByText('The owners have not created one yet.')).toBeVisible()
})

it('lets an administrator invite somebody to Wellspace', async () => {
  const { user, changes } = openStudio('', {
    'GET /session': () => ({ person: { ...PERSON, is_administrator: true } }),
    'POST /studio/invitations': () => ISSUED,
  })
  await user.type(await screen.findByLabelText('Email'), 'bo@example.org{Enter}')
  const link = await screen.findByLabelText('Invitation link')
  expect(link).toHaveValue(ISSUED.link)
  expect(screen.getByLabelText('Email')).toHaveValue('')
  await user.click(link)
  await user.click(button('Copy link'))
  expect(await navigator.clipboard.readText()).toBe(ISSUED.link)
  expect(changes()).toEqual([['POST /invitations', { email: 'bo@example.org' }]])
})
