import type { SurveyDocument } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { asking } from '../../../../tests/editor-world'
import { openStudio, SURVEY } from '../../../../tests/studio-world'
import { withChanged } from './document'

const button = (name: string) => screen.getByRole('button', { name })
const ABOUT = 'About the person: asked only once, with the first spot'

const AGE = QUESTION_TYPES.slider.create('age', { de: 'Alter' })
const MOOD = QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' })
const WISH = QUESTION_TYPES.text.create('wish', { de: 'Wunsch' })
const FULL: SurveyDocument = {
  ...asking(AGE, MOOD, WISH),
  others_answers: { shown: true, approval: true, questions: ['age', 'wish'] },
}

it('[A19] shows nobody else what is about the person, from the moment it is marked', async () => {
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => ({ ...SURVEY, document: FULL }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: 'Questions' }))
  const about = screen.getByRole('switch', { name: ABOUT })
  expect(about).not.toBeChecked()
  await studio.user.click(about)
  expect(about).toBeChecked()
  expect(button('Alter Slider · About the person')).toHaveAttribute('aria-pressed', 'true')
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
