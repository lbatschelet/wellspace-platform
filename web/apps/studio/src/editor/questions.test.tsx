import type { Problem, SurveyDocument } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { fireEvent, screen, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { asking, openPart } from '../../../../tests/editor-world'
import { around, nth } from '../../../../tests/in-front'
import { AS_REVIEWER } from '../../../../tests/studio-world'
import { newQuestionnaire, newSurvey } from './document'

const button = (name: string | RegExp) => screen.getByRole('button', { name })
/** Opens a question or a draw. After its name stands what it is. */
const row = (name: string) => button(new RegExp(`^${name} `))
const isOpen = (name: string) => row(name).getAttribute('aria-pressed') === 'true'
const dialog = () => within(screen.getByRole('dialog'))
const retired = () => screen.getByRole('switch', { name: 'Retired: no longer asked, answers stay' })
const required = () => screen.getByRole('switch', { name: 'Required: people have to answer' })

const MOOD = QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' })
const WISH = QUESTION_TYPES.text.create('wish', { de: 'Wunsch' })
const WHY = QUESTION_TYPES.text.create('why', { de: 'Warum' })
const FULL = asking(MOOD, WISH, WHY)
const TWO: SurveyDocument = {
  ...FULL,
  questionnaires: [...FULL.questionnaires, newQuestionnaire(FULL, 'Kurz')],
}
const DRAWN: SurveyDocument = {
  ...FULL,
  questionnaires: [
    {
      ...nth(FULL.questionnaires, 0),
      slots: [
        { kind: 'fixed', question: 'mood', required: false },
        { kind: 'pool', questions: ['wish'], draw: 1, required: false },
      ],
    },
  ],
}

const part = (document = FULL, more = {}) => openPart('Questions', document, more)
const missing = (...where: string[]) => ({
  'GET /problems': () => ({
    problems: where.map((place): Problem => ({ code: 'made_up', message: 'Wrong.', where: place })),
  }),
})

const scrolled = vi.fn()
beforeEach(() => {
  scrolled.mockClear()
  Element.prototype.scrollIntoView = scrolled
})

it('[V19] writes a question, orders it and shows it as participants see it, all in one place', async () => {
  const { user, saved } = await part(newSurvey('Hitze'))
  expect(screen.getByText('No questions yet')).toBeVisible()
  await user.click(button('Add a question'))
  await user.click(dialog().getByRole('button', { name: 'Close' }))
  expect(screen.queryByRole('dialog')).toBeNull()

  await user.click(button('Add a question'))
  await user.type(dialog().getByLabelText('Question'), ' Wie warm? ')
  await user.click(dialog().getByRole('button', { name: 'Slider A scale between two ends' }))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(isOpen('Wie warm\\?')).toBe(true)

  await user.type(screen.getByLabelText('Question (de)'), '!')
  await user.type(screen.getByLabelText('Hint, optional (de)'), 'Jetzt')
  await user.click(required())
  expect(button('Wie warm?! Slider · Required')).toBeVisible()
  // The preview can be tried out, and changes nothing.
  const preview = screen.getByRole('slider', { name: 'Wie warm?!' })
  fireEvent.change(preview, { target: { value: '80' } })
  expect(preview).toHaveValue('80')
  expect(screen.getByRole('group', { name: /Wie warm\?!.*required/ })).toBeVisible()

  // What has no text yet is called by its type.
  await user.click(button('Add a question'))
  await user.click(dialog().getByRole('button', { name: new RegExp(`^${QUESTION_TYPES.text.name}`) }))
  expect(isOpen('text')).toBe(true)
  fireEvent.keyDown(button('Move text, 2 of 2'), { key: 'ArrowUp' })
  const { questions, questionnaires } = await saved()
  expect(questions).toMatchObject([
    { key: 'wie-warm', label: { de: 'Wie warm?!' }, help: { de: 'Jetzt' } },
    { key: 'text', label: {} },
  ])
  expect(questionnaires[0]?.slots).toEqual([
    { kind: 'fixed', question: 'text', required: false },
    { kind: 'fixed', question: 'wie-warm', required: true },
  ])
})

it('opens the first question that is asked, and another one at the top of the page', async () => {
  const slots = [...nth(FULL.questionnaires, 0).slots].reverse()
  const { user, view } = await part({
    ...FULL,
    questionnaires: [{ ...nth(FULL.questionnaires, 0), slots }],
  })
  const page = view.container.querySelector('.build')
  expect(isOpen('Warum')).toBe(true)
  expect(page).toHaveAttribute('data-open', 'false')
  await user.click(row('Wunsch'))
  expect([isOpen('Warum'), isOpen('Wunsch')]).toEqual([false, true])
  expect(screen.getByLabelText('Question (de)')).toHaveValue('Wunsch')
  expect(scrolled).toHaveBeenCalledWith({ block: 'nearest' })
  // On a phone only one of the two is there at a time.
  expect(page).toHaveAttribute('data-open', 'true')
  await user.click(button('Back to the order'))
  expect(page).toHaveAttribute('data-open', 'false')
})

it('takes a question out of the order and asks it again, and keeps what was written', async () => {
  const { user, saved } = await part()
  expect(screen.queryByText('Not asked here')).toBeNull()
  await user.click(row('Wunsch'))
  await user.click(button('Do not ask here'))
  const loose = around(screen.getByRole('heading', { name: 'Not asked here' }), 'section')
  expect(loose.getByRole('button', { name: /^Wunsch/ })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByRole('button', { name: 'Do not ask here' })).toBeNull()
  expect(screen.queryByRole('switch', { name: /^Required/ })).toBeNull()
  expect(screen.queryByRole('group', { name: /required/ })).toBeNull()

  await user.click(loose.getByRole('button', { name: 'Ask here' }))
  expect(screen.queryByText('Not asked here')).toBeNull()
  await user.click(required())
  expect((await saved()).questionnaires[0]?.slots).toMatchObject(
    ['mood', 'why', 'wish'].map((question) => ({ question, required: question === 'wish' })),
  )
})

it('offers no retired question', async () => {
  const { user, saved } = await part()
  await user.click(retired())
  expect(screen.getByText('Retired')).toBeVisible()
  await user.click(button('Do not ask here'))
  expect(screen.queryByRole('button', { name: 'Ask here' })).toBeNull()
  await user.click(button('Random draw'))
  expect(screen.queryByRole('checkbox')).toBeNull()
  expect(screen.getByText(/^Every question is already asked by itself/)).toBeVisible()
  expect((await saved()).questions[0]).toMatchObject({ key: 'mood', retired: true })
})

it('[V15] copies a question and opens the copy', async () => {
  const { user, saved } = await part()
  await user.click(row('Wunsch'))
  await user.click(button('Copy question'))
  expect(screen.getByLabelText('Question (de)')).toHaveValue('Wunsch (copy)')
  expect((await saved()).questions.map(({ key }) => key)).toEqual(['mood', 'wish', 'wish-2', 'why'])
})

it('[V5] deletes one question, and only that one', async () => {
  const { user, saved, view } = await part()
  await user.click(row('Wunsch'))
  await user.click(button('Delete'))
  expect(isOpen('Stimmung')).toBe(true)
  expect(view.container.querySelector('.build')).toHaveAttribute('data-open', 'false')
  const { questions, questionnaires } = await saved()
  expect(questions.map(({ key }) => key)).toEqual(['mood', 'why'])
  expect(questionnaires[0]?.slots).toMatchObject([{ question: 'mood' }, { question: 'why' }])
})

it('calls a question by its key as long as it has no text', async () => {
  await part({ ...FULL, questions: [{ ...MOOD, label: { de: ' ' } }] })
  expect(row('mood')).toBeVisible()
})

it('draws questions at random from those that were ticked', async () => {
  const { user, saved, view } = await part()
  for (const name of ['Wunsch', 'Warum']) {
    await user.click(row(name))
    await user.click(button('Do not ask here'))
  }
  await user.click(button('Random draw'))
  await user.click(button('Random draw'))
  const draws = () => screen.getAllByRole('button', { name: /^Random draw 1 of 0 questions/ })
  expect(draws().map((entry) => entry.getAttribute('aria-pressed'))).toEqual(['false', 'true'])
  await user.click(button('Do not ask here'))
  expect(isOpen('Stimmung')).toBe(true)
  expect(view.container.querySelector('.build')).toHaveAttribute('data-open', 'false')
  expect(button('Move Random draw, 2 of 2')).toBeVisible()

  await user.click(nth(draws(), 0))
  for (const name of ['Wunsch', 'Warum']) await user.click(screen.getByRole('checkbox', { name }))
  for (const round of [1, 2]) {
    await user.click(screen.getByRole('checkbox', { name: 'Wunsch' }))
    expect(button(`Random draw 1 of ${round} questions`)).toBeVisible()
  }
  expect(screen.queryByRole('checkbox', { name: 'Stimmung' })).toBeNull()
  expect(screen.queryByText(/already asked by itself/)).toBeNull()
  const count = screen.getByLabelText('How many are asked')
  expect(count).toHaveAttribute('max', '2')
  fireEvent.change(count, { target: { value: '0' } })
  expect(count).toHaveValue(1)
  fireEvent.change(count, { target: { value: '2' } })
  fireEvent.change(count, { target: { value: '1' } })
  expect(count).toHaveValue(1)
  fireEvent.change(count, { target: { value: '2' } })
  await user.click(required())
  expect(button('Random draw 2 of 2 questions · Required')).toBeVisible()
  expect((await saved()).questionnaires[0]?.slots).toEqual([
    { kind: 'fixed', question: 'mood', required: false },
    { kind: 'pool', questions: ['why', 'wish'], draw: 2, required: true },
  ])
})

it('moves the line itself, so that it is still held while it is dragged on', async () => {
  await part()
  const line = row('Stimmung').closest('li')
  fireEvent.keyDown(button('Move Stimmung, 1 of 3'), { key: 'ArrowDown' })
  expect(button('Move Stimmung, 2 of 3').closest('li')).toBe(line)
})

it('keeps a draw open while a question moves past it', async () => {
  const { user } = await part(DRAWN)
  await user.click(row('Random draw'))
  fireEvent.keyDown(button('Move Stimmung, 1 of 2'), { key: 'ArrowDown' })
  expect(button('Move Random draw, 1 of 2')).toBeVisible()
  expect(isOpen('Random draw')).toBe(true)
})

it('opens a question from inside a draw, and takes it out there', async () => {
  const { user, saved } = await part(DRAWN)
  await user.click(row('Wunsch'))
  // Whether it is required belongs to the draw.
  expect(screen.queryByRole('switch', { name: /^Required/ })).toBeNull()
  await user.click(button('Do not ask here'))
  expect((await saved()).questionnaires[0]?.slots).toMatchObject([{ question: 'mood' }, { questions: [] }])
})

it('[V14] marks what is incomplete in the order itself', async () => {
  await part(
    DRAWN,
    missing('questions.wish.label.fr', 'questions.moody.label', 'questionnaires.main.slots.1'),
  )
  await screen.findAllByText('Incomplete')
  const marked = ['Stimmung', 'Random draw', 'Wunsch', 'Warum'].map(
    (name) => around(row(name), '.build-row').queryByText('Incomplete') !== null,
  )
  expect(marked).toEqual([false, true, true, false])
  expect(screen.queryByText('Retired')).toBeNull()
})

it('marks a question whose place in the order is wrong', async () => {
  await part(FULL, missing('questionnaires.main.slots.1', 'questionnaires.kurz.slots.0'))
  const mark = await screen.findByText('Incomplete')
  expect(around(mark, '.build-row').getByRole('button', { name: /^Wunsch/ })).toBeVisible()
})

it('[V19] writes the next question into the questionnaire that is shown', async () => {
  const { user, saved } = await part(TWO)
  await user.click(row('Wunsch'))
  await user.click(screen.getByRole('radio', { name: 'Kurz' }))
  expect(isOpen('Stimmung')).toBe(true)
  await user.click(button('Add a question'))
  await user.type(dialog().getByLabelText('Question'), 'Wie laut?')
  await user.click(dialog().getByRole('button', { name: /^Slider/ }))
  await user.click(nth(screen.getAllByRole('button', { name: 'Ask here' }), 2))
  const { questionnaires } = await saved()
  expect(questionnaires.map(({ slots }) => slots.length)).toEqual([3, 2])
  expect(questionnaires[1]?.slots).toMatchObject([{ question: 'wie-laut' }, { question: 'why' }])
})

it('[V14] leads to the questionnaire in which something is missing', async () => {
  const { user } = await openPart('Texts', TWO, missing('questionnaires.kurz', 'questions.why.label.de'))
  await user.click(await screen.findByRole('button', { name: 'Kurz' }))
  expect(screen.getByRole('radio', { name: 'Kurz' })).toBeChecked()
  expect(scrolled).toHaveBeenCalledWith()
  expect(screen.getAllByRole('button', { name: 'Ask here' })).toHaveLength(3)
  // A question can be written whichever questionnaire is shown.
  await user.click(screen.getByRole('button', { name: 'Warum' }))
  expect(isOpen('Warum')).toBe(true)
  expect(screen.getByRole('radio', { name: 'Kurz' })).toBeChecked()
})

it('copes with a questionnaire that has no name and asks for something unknown', async () => {
  await part({ ...FULL, questions: [], questionnaires: [{ ...nth(FULL.questionnaires, 0), name: '' }] })
  expect(screen.getByText('No questions yet')).toBeVisible()
  expect(screen.queryByRole('radio', { name: 'main' })).toBeNull()
  expect(screen.queryByRole('region', { name: 'Preview' })).toBeNull()
})

it('makes a second questionnaire the default, and retires the first', async () => {
  const start = newSurvey('')
  const nameless = { ...start, questionnaires: [{ ...nth(start.questionnaires, 0), name: '' }] }
  const { user, saved } = await part(nameless)
  await user.click(button('Another questionnaire for some stations'))
  await user.click(dialog().getByRole('button', { name: 'Close' }))
  await user.click(button('Another questionnaire for some stations'))
  await user.type(screen.getByLabelText('Name, for you only'), 'Kurz{Enter}')
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('radio', { name: 'Kurz' })).toBeChecked()
  const unused = { name: 'Retired: no longer used' }
  await user.click(screen.getByRole('switch', unused))
  expect(screen.getByRole('switch', unused)).toBeChecked()
  // Whatever is asked by default is in use.
  await user.click(button('Make default'))
  expect(screen.queryByRole('switch', unused)).toBeNull()
  expect(screen.getByText('Asked wherever no other one was chosen')).toBeVisible()

  await user.click(screen.getByRole('radio', { name: 'main' }))
  await user.click(screen.getByRole('switch', unused))
  expect(await saved()).toMatchObject({
    default_questionnaire: 'kurz',
    questionnaires: [
      { key: 'main', retired: true },
      { key: 'kurz', name: 'Kurz', retired: false },
    ],
  })
})

it('lets one choose the default if a survey has none', async () => {
  const { user, saved } = await part({ ...FULL, default_questionnaire: null })
  await user.click(button('Make default'))
  expect((await saved()).default_questionnaire).toBe('main')
})

it('[V2] lets reviewers open every question and change none', async () => {
  const { user, view } = await part(DRAWN, AS_REVIEWER)
  for (const name of ['Random draw', 'Stimmung', 'Wunsch', 'Warum']) {
    await user.click(row(name))
    expect(isOpen(name)).toBe(true)
    const usable = [...view.container.querySelectorAll('.build :is(button, input, textarea, select)')]
      .filter((entry) => !entry.matches(':disabled') && !entry.closest('.ws-sheet'))
      .map((entry) => entry.textContent)
    expect(usable).toEqual([
      ...['Stimmung Slider', 'Random draw 1 of 1 questions', `Wunsch ${QUESTION_TYPES.text.name}`],
      ...[`Warum ${QUESTION_TYPES.text.name}`, 'Back to the order'],
    ])
  }
})
