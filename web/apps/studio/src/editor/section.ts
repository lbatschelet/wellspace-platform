import type { SurveyDocument } from '@wellspace/api'
import type { Writing } from '@wellspace/questions/editors'

/** What every section of the survey editor is given. */
export interface SectionProps {
  survey: SurveyDocument
  onChange: (survey: SurveyDocument) => void
  writing: Writing
  /** The part of the web address that belongs to this survey. */
  address: string
}
