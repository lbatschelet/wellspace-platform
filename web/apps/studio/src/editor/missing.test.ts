import type { Problem } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { expect, it } from 'vitest'

import { newQuestionnaire, newStation, newSurvey, withQuestion } from './document'
import { gapsIn } from './missing'

const SHADE = QUESTION_TYPES.text.create('shade', { de: 'Schatten' })
const WITH_QUESTION = withQuestion(newSurvey('Hitze'), SHADE)
const ROOF = { key: 'roof', name: { de: 'Dach' }, lowest: 10, highest: 13 }
const SURVEY = { ...WITH_QUESTION, stations: [newStation(WITH_QUESTION, 'Brunnen')], floors: [ROOF] }

const problem = (where: string, code = 'text_missing'): Problem => ({ code, message: code, where })
/** Name, section, question or questionnaire, and language of every gap. */
const gaps = (...problems: Problem[]) =>
  gapsIn(SURVEY, problems).map(({ name, spot }) => [
    name,
    spot?.section,
    spot?.question ?? spot?.questionnaire,
    spot?.language,
  ])

it('[V14] gives the place in the editor for everything the server can miss', () => {
  expect(
    gaps(
      problem('title.fr'),
      problem('info.fr'),
      problem('consent.fr'),
      problem('logos.1.name.fr'),
      problem('default_language', 'default_language'),
      problem('questions.shade.label.fr'),
      problem('questionnaires.main', 'no_questions'),
      problem('default_questionnaire', 'default_questionnaire'),
      problem('stations.brunnen.name.fr'),
      problem('floors.roof.name.fr'),
      problem('place', 'place_missing'),
      problem('marker_question', 'marker_question'),
      problem('others_answers', 'question_gone'),
    ),
  ).toEqual([
    ['Title', 'texts', null, 'fr'],
    ['Information', 'texts', null, 'fr'],
    ['Consent, optional', 'texts', null, 'fr'],
    ['Logos', 'texts', null, 'fr'],
    ['Default language', 'texts', null, null],
    ['Schatten', 'questions', 'shade', 'fr'],
    ['Main', 'questions', 'main', null],
    ['Questionnaires', 'questions', null, null],
    ['Brunnen', 'stations', null, 'fr'],
    ['Dach', 'settings', null, 'fr'],
    ['Place', 'settings', null, null],
    ['Colour of the markers', 'settings', null, null],
    ['Answers of other people', 'settings', null, null],
  ])
})

it('names what is missing in the same question once, and keeps two questions apart', () => {
  const problems = [
    ...[problem('questions.shade.label.fr'), problem('questions.shade.low.fr')],
    ...[
      problem('questions.other.label.fr'),
      problem('logos.1.name.fr'),
      problem('logos.2', 'picture_not_ready'),
    ],
  ]
  expect(gapsIn(SURVEY, problems).map((gap) => [gap.name, gap.problems.length])).toEqual([
    ['Schatten', 2],
    ['Questions', 1],
    ['Logos', 2],
  ])
})

it('leads to no part of the editor for the app’s own texts', () => {
  expect(gapsIn(SURVEY, [problem('words.fr', 'words_missing')])).toMatchObject([
    { name: 'App texts', spot: null },
  ])
})

it('tells the key of a questionnaire from the key of a question', () => {
  expect(gapsIn(SURVEY, [problem('questionnaires.main', 'no_questions')])[0]?.spot).toEqual({
    ...{ section: 'questions', question: null, questionnaire: 'main', language: null },
  })
  expect(gapsIn(SURVEY, [problem('questions.shade.label.fr')])[0]?.spot).toMatchObject({
    ...{ question: 'shade', questionnaire: null },
  })
})

it('takes no language for the key of a questionnaire', () => {
  const french = { ...newQuestionnaire(SURVEY, 'French'), key: 'fr' }
  const survey = { ...SURVEY, questionnaires: [...SURVEY.questionnaires, french] }
  expect(gapsIn(survey, [problem('title.fr')])).toMatchObject([{ name: 'Title' }])
})

it('falls back to the part for what is no longer there', () => {
  expect(gaps(problem('stations.gone.name.fr'), problem('questionnaires.gone', 'no_questions'))).toEqual([
    ['Stations', 'stations', null, 'fr'],
    ['Questionnaires', 'questions', 'gone', null],
  ])
})
