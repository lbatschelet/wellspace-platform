import type { StudioSurvey } from '@wellspace/api'
import { Card } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { read } from '../data'
import { t } from '../words'

interface ToDoProps {
  project: string
  survey: StudioSurvey
  /** How many answers still wait for somebody to approve them. */
  waiting: number
}

/** What somebody still has to do, each with the page where it is done. */
export function ToDo({ project, survey, waiting }: ToDoProps) {
  const { data } = useSuspenseQuery(read.problems(project, survey.id, survey.revision))
  const draft = draftToDo(survey, data.problems.length)
  return (
    <Card title={t('Still to do')}>
      {waiting > 0 || draft ? (
        <ul className="to-do">
          {waiting > 0 && (
            <li>
              <Link to="answers?shelf=waiting">
                {t('Answers waiting for approval: {waiting}', { waiting })}
              </Link>
            </li>
          )}
          {draft && (
            <li>
              <Link to="edit">{draft}</Link>
            </li>
          )}
        </ul>
      ) : (
        <p>{t('Nothing at the moment.')}</p>
      )}
    </Card>
  )
}

/** What keeps the draft from being what participants see. */
function draftToDo({ published }: StudioSurvey, missing: number): string | null {
  if (missing > 0) return t('Missing before you can publish: {missing}', { missing })
  const latest = published.at(-1)
  if (!latest) return t('The survey is ready, but not published yet.')
  return latest.changed ? t('Your later changes are not visible to them yet.') : null
}
