import { unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty, Notice } from '@wellspace/design'
import { useSuspenseQueries, useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { api, read } from '../data'
import { usePerson } from '../Frame'
import { ErrorNotice, formatTime, NameForm, Page } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { InviteForm } from './InviteForm'
import { t } from '../words'

export function ProjectsPage() {
  const person = usePerson()
  const [{ data: projects }, { data: deleted }] = useSuspenseQueries({
    queries: [read.projects(), read.deletedProjects()],
  })
  return (
    <Page title={t('Your projects')}>
      {projects.length === 0 && (
        <Empty title={t('No projects yet')}>
          {person.can_create_projects
            ? t('A project holds your surveys, places and answers. Create the first one below.')
            : t('Once someone invites you to a project, you find it here.')}
        </Empty>
      )}
      <div className="cards">
        {projects.map((project) => (
          <Link key={project.id} to={`projects/${project.id}`} className="card-link">
            <Card title={project.name}>
              <Badge>{project.role === 'owner' ? t('Owner') : t('Reviewer')}</Badge>
            </Card>
          </Link>
        ))}
      </div>
      {person.can_create_projects && <NewProject />}
      {deleted.length > 0 && <Deleted projects={deleted} />}
      {person.is_administrator && <ForAdministrators />}
    </Page>
  )
}

function ForAdministrators() {
  return (
    <>
      <Reports />
      <Card title={t('App texts')}>
        <p>{t('The buttons, hints and messages that every survey begins with.')}</p>
        <Link to="texts">{t('Change the texts for all projects')}</Link>
      </Card>
      <Card title={t('Accounts')}>
        <p>{t('Let someone in again who lost their passkey, or switch an account off.')}</p>
        <Link to="accounts">{t('See all accounts')}</Link>
      </Card>
      <Card title={t('Invite someone to Wellspace')}>
        <p>{t('They get their own account and can create projects.')}</p>
        <InviteForm
          invite={({ email }) => unwrap(api.POST('/api/studio/invitations', { body: { email } }))}
        />
      </Card>
    </>
  )
}

function Reports() {
  const { data: reports } = useSuspenseQuery(read.reports())
  const count = reports.filter(({ done }) => !done).length
  return (
    <Card title={t('Reports')}>
      <p>{t('Problems and ideas that people told you.')}</p>
      <Link to="reports">{count > 0 ? t('See {count} new reports', { count }) : t('See all reports')}</Link>
    </Card>
  )
}

function NewProject() {
  const navigate = useNavigate()
  const create = useAction((name: string) => unwrap(api.POST('/api/studio/projects', { body: { name } })), {
    refresh: ['projects'],
    onDone: (project) => void navigate(`projects/${project.id}`),
  })
  return (
    <Card title={t('New project')}>
      <ErrorNotice error={create.error} />
      <NameForm label={t('Name')} button={t('Create project')} busy={create.busy} onSubmit={create.attempt} />
    </Card>
  )
}

function Deleted({ projects }: { projects: { id: string; name: string; deleted_at: string }[] }) {
  const restore = useAction(
    (project: string) =>
      unwrap(api.POST('/api/studio/deleted-projects/{project}/restore', { params: { path: { project } } })),
    { refresh: [] },
  )
  return (
    <Card title={t('Deleted projects')}>
      <Notice>{t('Deleted projects are erased for good after 30 days.')}</Notice>
      <ErrorNotice error={restore.error} />
      {projects.map((project) => (
        <div key={project.id} className="line">
          <span>
            {t('{name}, deleted {time}', { name: project.name, time: formatTime(project.deleted_at) })}
          </span>
          <Button
            size="small"
            disabled={restore.busy}
            onClick={() => {
              restore.run(project.id)
            }}
          >
            {t('Bring back')}
          </Button>
        </div>
      ))}
    </Card>
  )
}
