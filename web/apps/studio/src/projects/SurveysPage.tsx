import { type SurveySummary, unwrap } from '@wellspace/api'
import { Badge, Card, Empty } from '@wellspace/design'
import { toKey } from '@wellspace/questions/editors'
import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { api, read } from '../data'
import { newSurvey } from '../editor/document'
import { ErrorNotice, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'

export function SurveysPage() {
  const project = useProject()
  const { data: surveys } = useSuspenseQuery(read.surveys(project.id))
  return (
    <Page title="Surveys">
      {surveys.length === 0 && (
        <Empty title="No surveys yet">
          {project.isOwner ? 'Give the first one a title to begin.' : 'The owners have not created one yet.'}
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
  if (published === 0) return <Badge>Draft</Badge>
  return open ? <Badge kind="success">Open</Badge> : <Badge kind="warning">Closed</Badge>
}

function SurveyCard({ survey }: { survey: SurveySummary }) {
  const title = Object.values(survey.title)[0] ?? survey.key
  return (
    <Card title={title} actions={<StateBadge {...survey} />}>
      <p>
        {survey.answers} answers{survey.waiting > 0 && `, ${survey.waiting} waiting for approval`}
      </p>
      <div className="line">
        <Link to={`surveys/${survey.id}`}>Edit survey</Link>
        <Link to={`surveys/${survey.id}/answers`}>See answers</Link>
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
      onDone: (survey) => void navigate(`surveys/${survey.id}`),
    },
  )
  return (
    <Card title="New survey">
      <ErrorNotice error={create.error} />
      <NameForm label="Title" button="Create survey" busy={create.busy} onSubmit={create.run} />
    </Card>
  )
}
