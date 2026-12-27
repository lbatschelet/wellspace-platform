import { screen } from '@testing-library/react'

import { newSurvey, withQuestion } from '../apps/studio/src/editor/document'
import type { Submission } from '../packages/api/src/index.ts'
import { QUESTION_TYPES } from '../packages/questions/src/editors/index.ts'
import { around } from './in-front'
import type { Reply } from './server'
import { NOON, SURVEY } from './studio-world'

/** A survey with one question, and what people have answered. */

/** The button that opens a line carries its time. */
export const AT_NOON = /^\d.*2027/
export const PAGE = '/projects/p1/surveys/s1/answers'

export const DOCUMENT = withQuestion(newSurvey('Hitze'), QUESTION_TYPES.text.create('wish', { de: 'Wunsch' }))
export const SUBMISSION: Submission = {
  ...{
    id: 'a1',
    created_at: NOON,
    language: 'de',
    survey_version: 1,
    station: '',
    floor: '',
    set_aside: null,
  },
  ...{ approval: 'waiting', position: { e: 2_681_250, n: 1_249_250, h: 402 } },
  answers: [{ question: 'wish', state: 'answered', value: 'Bäume' }],
  files: [],
}
export const many = (count: number, changes: Partial<Submission> = {}) =>
  Array.from({ length: count }, (_, index) => ({ ...SUBMISSION, id: `a${index}`, ...changes }))

export const survey: Record<string, Reply> = { 'GET /surveys/s1': () => ({ ...SURVEY, document: DOCUMENT }) }

export const row = async (text: string) => around(await screen.findByText(text), 'tr')
