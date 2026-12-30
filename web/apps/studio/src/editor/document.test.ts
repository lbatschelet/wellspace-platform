import type { SurveyDocument } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { beforeEach, expect, test, vi } from 'vitest'

import {
  copied,
  fixedSlot,
  LANGUAGES,
  newQuestionnaire,
  newStation,
  newSurvey,
  withCopy,
  withLanguage,
  withoutQuestion,
  withQuestion,
} from './document'

const comfort = QUESTION_TYPES.slider.create('comfort', { de: 'Wie wohl?' })
const wish = QUESTION_TYPES.text.create('wish', { de: 'Was fehlt?' })
let survey: SurveyDocument

beforeEach(() => {
  survey = withQuestion(withQuestion(newSurvey('Hitze'), comfort), wish)
})

test('a new question is asked at once, and the first slider colours the markers', () => {
  expect(survey.questionnaires[0]?.slots).toEqual([
    { kind: 'fixed', question: 'comfort', required: false },
    { kind: 'fixed', question: 'wish', required: false },
  ])
  expect(survey.marker_question).toBe('comfort')
  const second = QUESTION_TYPES.slider.create('noise', { de: 'Wie laut?' })
  expect(withQuestion(survey, second).marker_question).toBe('comfort')
  expect(withQuestion(newSurvey('Hitze'), wish).marker_question).toBeNull()
  const short = newQuestionnaire(survey, 'Kurz')
  const both = { ...newSurvey('Hitze'), questionnaires: [...newSurvey('Hitze').questionnaires, short] }
  expect(withQuestion(both, wish).questionnaires[1]).toEqual(short)
  expect(withQuestion(both, wish, 'kurz').questionnaires.map(({ slots }) => slots.length)).toEqual([0, 1])
})

test('a survey without a questionnaire gets one with its first question', () => {
  const empty = { ...newSurvey('Hitze'), questionnaires: [], default_questionnaire: null }
  expect(withQuestion(empty, wish).questionnaires).toEqual([
    { key: 'main', name: 'Main', slots: [fixedSlot('wish')], retired: false },
  ])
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

test('[V15] a copied question stands behind the first and is asked wherever that one is', () => {
  const [main] = survey.questionnaires
  if (!main) throw new Error('A new survey has a questionnaire.')
  const [, second] = main.slots
  const pool = { kind: 'pool' as const, questions: ['wish', 'comfort'], draw: 1, required: false }
  const required = { kind: 'fixed' as const, question: 'comfort', required: true }
  const before = {
    ...survey,
    questionnaires: [
      { ...main, slots: [required, second, pool].flatMap((slot) => slot ?? []) },
      { ...main, key: 'other', slots: [second].flatMap((slot) => slot ?? []) },
    ],
  }
  const after = withCopy(before, comfort, 'comfort-2')
  expect(after.questions).toEqual([
    comfort,
    { ...comfort, key: 'comfort-2', label: { de: 'Wie wohl? (copy)' } },
    wish,
  ])
  expect(after.questionnaires).toEqual([
    {
      ...main,
      slots: [
        required,
        { ...required, question: 'comfort-2' },
        second,
        { ...pool, questions: ['wish', 'comfort', 'comfort-2'] },
      ],
    },
    before.questionnaires[1],
  ])
  expect(after.marker_question).toBe('comfort')
})

test('[V15] a copied survey is the same under another title', () => {
  const both = { ...survey, title: { de: 'Hitze', fr: 'Chaleur' } }
  expect(copied(both)).toEqual({ ...both, title: { de: 'Hitze (copy)', fr: 'Chaleur' } })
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

test('languages are named in the language of the studio', () => {
  expect(LANGUAGES.map(({ code }) => code)).toHaveLength(10)
  expect(LANGUAGES).toContainEqual({ code: 'rm', name: 'Romansh' })
})

test('languages are named in German for a person who reads German', async () => {
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['de-CH'])
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('de-CH')
  vi.resetModules()
  const german = await import('./document')
  expect(german.LANGUAGES).toContainEqual({ code: 'rm', name: 'Rätoromanisch' })
})
