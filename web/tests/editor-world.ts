import { screen } from '@testing-library/react'

import { newSurvey, withQuestion } from '../apps/studio/src/editor/document'
import type { Question, SurveyDocument } from '../packages/api/src/index.ts'
import type { Reply } from './server'
import { openStudio, SURVEY } from './studio-world'

/** A survey whose only questionnaire asks these questions. */
export function asking(...questions: Question[]): SurveyDocument {
  return questions.reduce((survey, question) => withQuestion(survey, question), newSurvey('Hitze'))
}

/** Opens a part of the editor. `saved` presses the button and gives what the server then has. */
export async function openPart(name: string, document: SurveyDocument, more: Record<string, Reply> = {}) {
  let current = { ...SURVEY, document }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) =>
      (current = { ...current, ...(body as object), revision: current.revision + 1 }),
    ...more,
  })
  await studio.user.click(await screen.findByRole('radio', { name }))
  return {
    ...studio,
    saved: async () => {
      await studio.user.click(screen.getByRole('button', { name: 'Save' }))
      await screen.findByText('Everything is saved.')
      return current.document
    },
  }
}
