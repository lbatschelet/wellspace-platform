import type { StudioSurvey, SurveyDocument } from '@wellspace/api'
import type { ReactNode } from 'react'

import { nameOf } from '../editor/document'
import { StateBadge } from '../projects/SurveysPage'
import { t } from '../words'
import { Page } from './parts'

interface SurveyFrameProps {
  survey: StudioSurvey
  /** Its title may be newer than what is saved. */
  document: SurveyDocument
  /** To the other pages of the survey. */
  links: ReactNode
  children: ReactNode
}

/** A page about one survey, with its state and the way to what participants see. */
export function SurveyFrame({ survey, document, links, children }: SurveyFrameProps) {
  return (
    <Page
      title={nameOf(document.title, document.default_language, survey.key)}
      actions={<StateBadge open={survey.open} published={survey.published.length} />}
    >
      <div className="line">
        {links}
        {survey.published.length > 0 && (
          <a href={`/s/${survey.key}`} target="_blank" rel="noreferrer">
            {t('Open survey')}
          </a>
        )}
      </div>
      {children}
    </Page>
  )
}
