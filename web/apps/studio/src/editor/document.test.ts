import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { expect, test } from 'vitest'

import {
  newQuestionnaire,
  newStation,
  newSurvey,
  withLanguage,
  withoutQuestion,
  withQuestion,
} from './document'

const comfort = QUESTION_TYPES.slider.create('comfort', { de: 'Wie wohl?' })
const wish = QUESTION_TYPES.text.create('wish', { de: 'Was fehlt?' })
const survey = withQuestion(withQuestion(newSurvey('Hitze'), comfort), wish)

test('a new question is asked at once, and the first slider colours the markers', () => {
  expect(survey.questionnaires[0]?.slots).toEqual([
    { kind: 'fixed', question: 'comfort', required: false },
    { kind: 'fixed', question: 'wish', required: false },
  ])
  expect(survey.marker_question).toBe('comfort')
  expect(withQuestion(newSurvey('Hitze'), wish).marker_question).toBeNull()
  const short = newQuestionnaire(survey, 'Kurz')
  const both = { ...newSurvey('Hitze'), questionnaires: [...newSurvey('Hitze').questionnaires, short] }
  expect(withQuestion(both, wish).questionnaires[1]).toEqual(short)
})

test('[V5] a deleted question disappears everywhere, and nothing else does', () => {
  const used = {
    ...survey,
    others_answers: { shown: true, approval: true, questions: ['comfort', 'wish'] },
    questionnaires: survey.questionnaires.map((entry) => ({
      ...entry,
      slots: [
        ...entry.slots,
        { kind: 'pool' as const, questions: ['comfort', 'wish'], draw: 1, required: false },
      ],
    })),
  }
  const pool = { kind: 'pool', draw: 1, required: false }
  expect(withoutQuestion(used, 'comfort')).toEqual({
    ...used,
    questions: [wish],
    marker_question: null,
    others_answers: { shown: true, approval: true, questions: ['wish'] },
    questionnaires: [
      {
        ...survey.questionnaires[0],
        slots: [
          { kind: 'fixed', question: 'wish', required: false },
          { ...pool, questions: ['wish'] },
        ],
      },
    ],
  })
  expect(withoutQuestion(used, 'wish').marker_question).toBe('comfort')
  expect(withoutQuestion({ ...used, marker_question: null }, 'wish').marker_question).toBeNull()
})

test('two stations or questionnaires of the same name get different keys', () => {
  const once = { ...survey, stations: [newStation(survey, 'Brunnen')] }
  expect(once.stations[0]).toMatchObject({ key: 'brunnen', name: { de: 'Brunnen' } })
  expect(newStation(once, 'Brunnen').key).not.toBe('brunnen')
  expect(newQuestionnaire(survey, 'Main').key).not.toBe('main')
})

test('languages are added once and can be removed', () => {
  const both = withLanguage(withLanguage(survey, 'en', true), 'en', true)
  expect(both.languages).toEqual(['de', 'en'])
  expect(withLanguage(both, 'en', false).languages).toEqual(['de'])
})
