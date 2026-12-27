import type { SurveyDocument } from '@wellspace/api'
import type { Writing } from '@wellspace/questions/editors'

/** What every section of the survey editor is given. */
export interface SectionProps {
  survey: SurveyDocument
  onChange: (survey: SurveyDocument) => void
  writing: Writing
}

/** For the part with the questions: which one is open. */
export interface QuestionsProps extends SectionProps {
  open: string | null
  onOpen: (question: string | null) => void
}
