import { type SurveyDocument, type SurveySummary, unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty } from '@wellspace/design'
import { toKey } from '@wellspace/questions/editors'
import { useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { api, read } from '../data'
import { copied, nameOf, newSurvey } from '../editor/document'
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
          <SurveyCard key={survey.id} project={project} survey={survey} />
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

function SurveyCard({ project, survey }: { project: ReturnType<typeof useProject>; survey: SurveySummary }) {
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
        {project.isOwner && <CopyButton project={project.id} survey={survey.id} />}
      </div>
    </Card>
  )
}

/** Creates a survey and opens it. */
function useNewSurvey(project: string) {
  const navigate = useNavigate()
  return useAction(
    async (write: () => SurveyDocument | Promise<SurveyDocument>) => {
      const document = await write()
      // The address must be free on the whole platform, so it carries a few random letters.
      const title = nameOf(document.title, document.default_language, '')
      const key = `${toKey(title, [])}-${crypto.randomUUID().slice(0, 4)}`
      return unwrap(
        api.POST('/api/studio/projects/{project}/surveys', {
          ...{ params: { path: { project } }, body: { key, document } },
        }),
      )
    },
    {
      refresh: ['project', project],
      onDone: (survey) => void navigate(`surveys/${survey.id}/edit`),
    },
  )
}

function CopyButton({ project, survey }: { project: string; survey: string }) {
  const queries = useQueryClient()
  const create = useNewSurvey(project)
  return (
    <>
      <Button
        size="small"
        disabled={create.busy}
        onClick={() => {
          create.run(async () => {
            const { document } = await queries.query(read.survey(project, survey))
            return copied(document)
          })
        }}
      >
        {t('Copy survey')}
      </Button>
      <ErrorNotice error={create.error} />
    </>
  )
}

function NewSurvey({ project }: { project: string }) {
  const create = useNewSurvey(project)
  return (
    <Card title={t('New survey')}>
      <ErrorNotice error={create.error} />
      <NameForm
        label={t('Title')}
        button={t('Create survey')}
        busy={create.busy}
        onSubmit={(title) => create.attempt(() => newSurvey(title))}
      />
    </Card>
  )
}
