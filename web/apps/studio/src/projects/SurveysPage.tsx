import { type SurveySummary, unwrap } from '@wellspace/api'
import { Badge, Card, Empty } from '@wellspace/design'
import { toKey } from '@wellspace/questions/editors'
import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { api, read } from '../data'
import { newSurvey } from '../editor/document'
import { ErrorNotice, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

export function SurveysPage() {
  const project = useProject()
  const { data: surveys } = useSuspenseQuery(read.surveys(project.id))
  return (
    <Page title={t('Surveys')}>
      {surveys.length === 0 && (
        <Empty title={t('No surveys yet')}>
          {project.isOwner
            ? t('Give the first one a title to begin.')
            : t('The owners have not created one yet.')}
        </Empty>
      )}
      <div className="cards">
        {surveys.map((survey) => (
          <SurveyCard key={survey.id} survey={survey} />
        ))}
      </div>
      {project.isOwner && <NewSurvey project={project.id} />}
    </Page>
  )
}

export function StateBadge({ open, published }: { open: boolean; published: number }) {
  if (published === 0) return <Badge>{t('Draft')}</Badge>
  return open ? <Badge kind="success">{t('Open')}</Badge> : <Badge kind="warning">{t('Closed')}</Badge>
}

function SurveyCard({ survey }: { survey: SurveySummary }) {
  const title = Object.values(survey.title)[0] ?? survey.key
  const { answers, waiting } = survey
  return (
    <Card title={title} actions={<StateBadge {...survey} />}>
      <p>
        {waiting > 0
          ? t('{answers} answers, {waiting} waiting for approval', { answers, waiting })
          : t('{answers} answers', { answers })}
      </p>
      <div className="line">
        <Link to={`surveys/${survey.id}`}>{t('Overview')}</Link>
        <Link to={`surveys/${survey.id}/edit`}>{t('Edit survey')}</Link>
        <Link to={`surveys/${survey.id}/answers`}>{t('See answers')}</Link>
      </div>
    </Card>
  )
}

function NewSurvey({ project }: { project: string }) {
  const navigate = useNavigate()
  const create = useAction(
    (title: string) => {
      // The address must be free on the whole platform, so it carries a few random letters.
      const key = `${toKey(title, [])}-${crypto.randomUUID().slice(0, 4)}`
      const body = { key, document: newSurvey(title) }
      return unwrap(
        api.POST('/api/studio/projects/{project}/surveys', { params: { path: { project } }, body }),
      )
    },
    {
      refresh: ['project', project],
      onDone: (survey) => void navigate(`surveys/${survey.id}/edit`),
    },
  )
  return (
    <Card title={t('New survey')}>
      <ErrorNotice error={create.error} />
      <NameForm label={t('Title')} button={t('Create survey')} busy={create.busy} onSubmit={create.attempt} />
    </Card>
  )
}
