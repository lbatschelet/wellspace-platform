import type { SurveyDocument } from '@wellspace/api'
import { SCHEMES } from '@wellspace/design'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router'
import { beforeEach, expect, test, vi } from 'vitest'

import { newSurvey, withQuestion } from './document'
import { SettingsSection } from './SettingsSection'

const places = vi.hoisted(() => ({ list: [] as { id: string; name: string; url: string }[] }))
vi.mock('./usePlaces', () => ({ usePlaces: () => places.list }))
vi.mock('../ui/parts', async (original) => ({
  ...(await original<object>()),
  useProject: () => ({ look: { field: Object.values(SCHEMES)[0]?.field } }),
}))

const comfort = QUESTION_TYPES.slider.create('comfort', { de: 'Wie wohl?' })
const wish = QUESTION_TYPES.text.create('wish', { de: 'Was fehlt?' })

function edit() {
  let current = withQuestion(withQuestion(newSurvey('Hitze'), comfort), wish)
  function Example() {
    const [survey, setSurvey] = useState<SurveyDocument>(current)
    current = survey
    const writing = { language: 'de', defaultLanguage: 'de' }
    return <SettingsSection {...{ survey, writing }} onChange={setSurvey} />
  }
  render(<Example />, { wrapper: MemoryRouter })
  return () => current
}

beforeEach(() => {
  places.list = [{ id: 'p1', name: 'Turbinenplatz', url: '/p1' }]
})

test('a place is chosen from the finished ones', async () => {
  const survey = edit()
  const choice = screen.getByRole('combobox', { name: 'Where people leave their answers' })
  await userEvent.selectOptions(choice, 'Turbinenplatz')
  expect(survey().place).toBe('p1')
  await userEvent.selectOptions(choice, 'Choose a place …')
  expect(survey().place).toBeNull()
})

test('without a finished place the way to one is shown', () => {
  places.list = []
  edit()
  expect(screen.getByRole('link', { name: 'Create one' })).toBeVisible()
})

test('only questions with a scale can colour the markers', async () => {
  const survey = edit()
  const choice = screen.getByRole('combobox', { name: 'Colour shows the answer to' })
  expect(
    within(choice)
      .getAllByRole('option')
      .map((option) => option.textContent),
  ).toEqual(['No question, all markers are grey', 'Wie wohl?'])
  await userEvent.selectOptions(choice, 'No question, all markers are grey')
  expect(survey().marker_question).toBeNull()
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Colours' }), 'Brown to teal')
  expect(survey().palette).toBe('brownTeal')
})

test('the owner decides what participants see of each other', async () => {
  const survey = edit()
  expect(screen.queryByRole('checkbox', { name: 'Was fehlt?' })).toBeNull()
  await userEvent.click(screen.getByRole('switch', { name: 'Participants see each other’s markers' }))
  await userEvent.click(screen.getByRole('switch', { name: 'Only after an owner has approved them' }))
  await userEvent.click(screen.getByRole('checkbox', { name: 'Was fehlt?' }))
  expect(survey().others_answers).toEqual({ shown: true, approval: false, questions: ['wish'] })
  await userEvent.click(screen.getByRole('checkbox', { name: 'Was fehlt?' }))
  expect(survey().others_answers.questions).toEqual([])
})
