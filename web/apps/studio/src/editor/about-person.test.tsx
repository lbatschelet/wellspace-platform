import type { Slot, SurveyDocument } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { nth } from '../../../../tests/in-front'
import { openStudio, SURVEY } from '../../../../tests/studio-world'
import { newSurvey, withChanged, withQuestion } from './document'

const button = (name: string) => screen.getByRole('button', { name })
const ABOUT = 'About the person: asked only once, with the first spot'

const AGE = QUESTION_TYPES.slider.create('age', { de: 'Alter' })
const MOOD = QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' })
const WISH = QUESTION_TYPES.text.create('wish', { de: 'Wunsch' })
const FULL: SurveyDocument = {
  ...[AGE, MOOD, WISH].reduce(withQuestion, newSurvey('Hitze')),
  others_answers: { shown: true, approval: true, questions: ['age', 'wish'] },
}

it('[A19] shows nobody else what is about the person, from the moment it is marked', async () => {
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => ({ ...SURVEY, document: FULL }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: 'Questions' }))
  await studio.user.click(button('Alter'))
  const about = screen.getByRole('switch', { name: ABOUT })
  expect(about).not.toBeChecked()
  await studio.user.click(about)
  expect(about).toBeChecked()
  await studio.user.click(button('Done'))
  expect(screen.getAllByText('About the person')).toHaveLength(1)
  await studio.user.click(screen.getByRole('radio', { name: 'Place and display' }))
  const colour = screen.getByLabelText('Colour shows the answer to')
  expect(colour).toHaveValue('')
  expect(within(colour).queryByRole('option', { name: 'Alter' })).toBeNull()
  expect(within(colour).getByRole('option', { name: 'Stimmung' })).toBeInTheDocument()
  expect(screen.queryByRole('checkbox', { name: 'Alter' })).toBeNull()
  expect(screen.getByRole('checkbox', { name: 'Wunsch' })).toBeChecked()
})

it('[A19] takes back what others would have seen', () => {
  const { marker_question, others_answers } = withChanged(FULL, { ...AGE, about_person: true })
  expect(marker_question).toBeNull()
  expect(others_answers).toEqual({ shown: true, approval: true, questions: ['wish'] })
})

it('leaves what others see alone when something else changes', () => {
  const changed = withChanged(FULL, { ...AGE, help: { de: 'In Jahren' } })
  expect(changed).toEqual({ ...FULL, questions: [{ ...AGE, help: { de: 'In Jahren' } }, MOOD, WISH] })
})

it('previews a questionnaire in the order in which it is asked, with as many as are drawn', async () => {
  const survey = withChanged(FULL, { ...AGE, about_person: true })
  const slots: Slot[] = [
    { kind: 'fixed', question: 'age', required: false },
    { kind: 'pool', questions: ['mood', 'age'], draw: 1, required: false },
    { kind: 'fixed', question: 'wish', required: false },
  ]
  const document = { ...survey, questionnaires: [{ ...nth(survey.questionnaires, 0), slots }] }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: 'Questionnaires' }))
  // On the question itself, and on the draw that may give it.
  expect(screen.getAllByText('About the person')).toHaveLength(2)
  const asked = screen.getAllByRole('slider').map((slider) => slider.getAttribute('aria-label'))
  expect(asked).toEqual(['Stimmung', 'Alter'])
})
