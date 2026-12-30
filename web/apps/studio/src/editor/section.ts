import type { Problem, SurveyDocument } from '@wellspace/api'
import type { Writing } from '@wellspace/questions/editors'

/** What every section of the survey editor is given. */
export interface SectionProps {
  survey: SurveyDocument
  onChange: (survey: SurveyDocument) => void
  writing: Writing
}

/** For the part with the questions: what is open there. */
export interface QuestionsProps extends SectionProps {
  /** What is missing in the survey as it was saved. */
  problems: readonly Problem[]
  /** The key of a question, or the id of a random draw. */
  open: string | null
  onOpen: (id: string | null) => void
  /** The questionnaire that is shown. Null for the default one. */
  questionnaire: string | null
  onQuestionnaire: (key: string) => void
}
