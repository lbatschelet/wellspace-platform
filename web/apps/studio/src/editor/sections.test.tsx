import type { QuestionOf, SurveyDocument } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { fireEvent, screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { around, nth } from '../../../../tests/in-front'
import { openStudio, SURVEY } from '../../../../tests/studio-world'
import { newSurvey, withQuestion } from './document'

const button = (name: string) => screen.getByRole('button', { name })
const dialog = () => within(screen.getByRole('dialog'))

const MOOD = QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' })
const WISH = QUESTION_TYPES.text.create('wish', { de: 'Wunsch' })
const WHY = QUESTION_TYPES.text.create('why', { de: 'Warum' })
const FULL = [MOOD, WISH, WHY].reduce(withQuestion, newSurvey('Hitze'))

/** Opens a part of the editor. `saved` presses the button and gives what the server then has. */
async function part(name: string, document: SurveyDocument = FULL) {
  let current = { ...SURVEY, document }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) =>
      (current = { ...current, ...(body as object), revision: current.revision + 1 }),
  })
  await studio.user.click(await screen.findByRole('radio', { name }))
  return {
    ...studio,
    saved: async () => {
      await studio.user.click(button('Save'))
      await screen.findByText('Everything is saved.')
      return current.document
    },
  }
}

it('writes the texts in every language of the survey', async () => {
  const { user, saved } = await part('Texts')
  expect(screen.getByRole('switch', { name: 'German' })).toBeDisabled()
  await user.click(screen.getByRole('switch', { name: 'French' }))
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  await user.type(screen.getByLabelText('Title (fr)'), 'Chaleur')
  await user.type(screen.getByLabelText('Information (fr)'), 'Info')
  await user.type(screen.getByLabelText('Consent, optional (fr)'), 'Oui')
  await user.selectOptions(screen.getByLabelText('Default language'), 'fr')
  expect(await saved()).toMatchObject({
    ...{ languages: ['de', 'fr'], default_language: 'fr', title: { de: 'Hitze', fr: 'Chaleur' } },
    ...{ info: { fr: 'Info' }, consent: { fr: 'Oui' } },
  })
})

it('[V5] writes on in the default language once the other one is taken out', async () => {
  const { user, saved } = await part('Texts', { ...FULL, languages: ['de', 'fr'] })
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  await user.click(screen.getByRole('switch', { name: 'French' }))
  expect(screen.getByLabelText('Title (de)')).toHaveValue('Hitze')
  expect((await saved()).languages).toEqual(['de'])
})

it('adds a question of any type, and edits it at once', async () => {
  const { user, saved } = await part('Questions', newSurvey('Hitze'))
  expect(screen.getByText('No questions yet')).toBeVisible()
  await user.click(button(QUESTION_TYPES.slider.name))
  await user.click(dialog().getByRole('button', { name: 'Close' }))
  expect(screen.queryByRole('dialog')).toBeNull()
  await user.click(button(QUESTION_TYPES.slider.name))
  await user.type(dialog().getByLabelText('Question'), 'Wie warm?{Enter}')
  expect(screen.getByRole('dialog', { name: 'Wie warm?' })).toBeVisible()
  await user.type(dialog().getByLabelText('Question (de)'), '!')
  await user.type(dialog().getByLabelText('Hint, optional (de)'), 'Jetzt')
  // The preview can be tried out, and changes nothing.
  fireEvent.change(dialog().getByRole('slider', { name: 'Wie warm?!' }), { target: { value: '80' } })
  expect(dialog().getByRole('slider')).toHaveValue('80')
  await user.click(dialog().getByRole('switch', { name: 'Retired: no longer asked, answers stay' }))
  await user.click(button('Done'))
  expect(screen.getByText('Retired')).toBeVisible()
  const { questions } = await saved()
  expect(questions).toEqual([
    expect.objectContaining({
      key: 'wie-warm',
      label: { de: 'Wie warm?!' },
      help: { de: 'Jetzt' },
      retired: true,
    }),
  ])
})

it('[V15] copies a question and opens the copy', async () => {
  const { user, saved } = await part('Questions')
  await user.click(button('Wunsch'))
  await user.click(button('Copy question'))
  expect(screen.getByRole('dialog', { name: 'Wunsch (copy)' })).toBeVisible()
  await user.click(button('Done'))
  expect((await saved()).questions.map(({ key }) => key)).toEqual(['mood', 'wish', 'wish-2', 'why'])
})

it('[V5] deletes one question, and only that one', async () => {
  const { user, saved } = await part('Questions')
  await user.click(button('Wunsch'))
  await user.click(dialog().getByRole('button', { name: 'Close' }))
  await user.click(button('Wunsch'))
  await user.click(button('Delete'))
  expect(screen.queryByRole('dialog')).toBeNull()
  const { questions, questionnaires } = await saved()
  expect(questions.map(({ key }) => key)).toEqual(['mood', 'why'])
  expect(questionnaires[0]?.slots).toMatchObject([{ question: 'mood' }, { question: 'why' }])
})

it('calls a question by its key as long as it has no text', async () => {
  await part('Questions', { ...FULL, questions: [{ ...MOOD, label: { de: ' ' } }] })
  expect(button('mood')).toBeVisible()
})

it('sorts, requires, takes out and adds the questions of a questionnaire', async () => {
  const { user, saved } = await part('Questionnaires')
  // How they are shown is no choice: every switch belongs to one question.
  expect(screen.getAllByRole('switch').filter((entry) => !entry.closest('li'))).toEqual([])
  fireEvent.keyDown(button('Move Stimmung, 1 of 3'), { key: 'ArrowDown' })
  expect(button('Move Stimmung, 2 of 3')).toBeVisible()
  await user.click(button('Take out Wunsch'))
  await user.click(around(button('Take out Warum'), 'li').getByRole('switch'))
  await user.selectOptions(screen.getByLabelText('Add a question'), 'Wunsch')
  expect(screen.queryByLabelText('Add a question')).toBeNull()
  expect((await saved()).questionnaires[0]).toMatchObject({
    slots: [
      { question: 'mood', required: false },
      { question: 'why', required: true },
      { question: 'wish', required: false },
    ],
  })
})

it('draws questions at random from those that were ticked', async () => {
  const { user, saved } = await part('Questionnaires')
  for (const name of ['Take out Wunsch', 'Take out Warum']) await user.click(button(name))
  await user.click(button('Add a random draw'))
  await user.click(button('Add a random draw'))
  expect(screen.getAllByText('Random draw from 0 questions')).toHaveLength(2)
  await user.click(button('Move Random draw from 0 questions, 3 of 3'))
  await user.click(nth(screen.getAllByRole('button', { name: 'Take out Random draw from 0 questions' }), 1))
  const draw = around(screen.getByText('Random draw from 0 questions'), 'li')
  for (const name of ['Wunsch', 'Warum']) await user.click(draw.getByRole('checkbox', { name }))
  await user.click(draw.getByRole('checkbox', { name: 'Wunsch' }))
  await user.click(draw.getByRole('checkbox', { name: 'Wunsch' }))
  const count = draw.getByLabelText('How many are asked')
  fireEvent.change(count, { target: { value: '0' } })
  expect(count).toHaveValue(1)
  fireEvent.change(count, { target: { value: '2' } })
  expect((await saved()).questionnaires[0]?.slots).toEqual([
    { kind: 'fixed', question: 'mood', required: false },
    { kind: 'pool', questions: ['why', 'wish'], draw: 2, required: false },
  ])
  // The preview shows as many as a participant gets.
  expect(screen.getByRole('textbox', { name: 'Warum' })).toBeVisible()
})

it('shows a photo question as participants see it', async () => {
  const view = QUESTION_TYPES.photo.create('view', { de: 'Aussicht' })
  await part('Questionnaires', withQuestion(newSurvey('Hitze'), view))
  expect(screen.getByLabelText('Take a photo')).toBeInTheDocument()
  expect(screen.getByText(/Please show no faces and write no names/)).toBeVisible()
})

it('shows what follows once somebody has pointed at a spot, without a map', async () => {
  const spots = QUESTION_TYPES.spots.create('hot', { de: 'Wo ist es heiss?' })
  await part('Questionnaires', withQuestion(newSurvey('Hitze'), spots))
  fireEvent.click(screen.getByRole('button', { name: 'Point at a spot on the map' }))
  expect(await screen.findByRole('textbox', { name: 'Spot 1: Why this spot?' })).toBeVisible()
})

it('shows every statement of a question block, as participants see them one by one', async () => {
  const option = (key: string) => ({ key, label: { de: key }, retired: false })
  const block = {
    ...(QUESTION_TYPES.block.create('sound', { de: 'Klang' }) as QuestionOf<'block'>),
    options: [option('nein'), option('ja')],
    statements: [option('ruhig'), option('laut')],
  }
  await part('Questionnaires', withQuestion(newSurvey('Hitze'), block))
  fireEvent.click(within(screen.getByRole('group', { name: 'ruhig' })).getByRole('radio', { name: 'ja' }))
  const [no, yes] = within(screen.getByRole('group', { name: 'laut' })).getAllByRole('radio')
  expect(no).not.toBeChecked()
  expect(yes).not.toBeChecked()
  expect(screen.getAllByRole('group', { name: 'Klang' })).toHaveLength(2)
})

it('copes with a questionnaire that has no name and asks for something unknown', async () => {
  await part('Questionnaires', {
    ...FULL,
    questions: [],
    questionnaires: [{ ...nth(FULL.questionnaires, 0), name: '' }],
  })
  expect(screen.getByRole('heading', { name: 'main' })).toBeVisible()
  expect(screen.queryByText('Preview')).toBeNull()
})

it('makes a second questionnaire the default, and retires the first', async () => {
  const { user, saved } = await part('Questionnaires', {
    ...FULL,
    questions: [],
    questionnaires: newSurvey('').questionnaires,
  })
  await user.type(screen.getByLabelText('Name, for you only'), 'Kurz{Enter}')
  expect(screen.getByLabelText('Name, for you only')).toHaveValue('')
  await user.click(button('Make default'))
  await user.click(screen.getByRole('switch', { name: 'Retired: no longer used' }))
  expect(await saved()).toMatchObject({
    default_questionnaire: 'kurz',
    questionnaires: [
      { key: 'main', retired: true },
      { key: 'kurz', name: 'Kurz', retired: false },
    ],
  })
})
