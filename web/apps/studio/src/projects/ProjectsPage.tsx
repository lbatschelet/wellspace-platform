import { unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty, Notice } from '@wellspace/design'
import { useSuspenseQueries } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { api, read } from '../data'
import { usePerson } from '../Frame'
import { ErrorNotice, formatTime, NameForm, Page } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { InviteForm } from './InviteForm'

export function ProjectsPage() {
  const person = usePerson()
  const [{ data: projects }, { data: deleted }] = useSuspenseQueries({
    queries: [read.projects(), read.deletedProjects()],
  })
  return (
    <Page title="Your projects">
      {projects.length === 0 && (
        <Empty title="No projects yet">
          {person.can_create_projects
            ? 'A project holds your surveys, places and answers. Create the first one below.'
            : 'Once someone invites you to a project, you find it here.'}
        </Empty>
      )}
      <div className="cards">
        {projects.map((project) => (
          <Link key={project.id} to={`projects/${project.id}`} className="card-link">
            <Card title={project.name}>
              <Badge>{project.role === 'owner' ? 'Owner' : 'Reviewer'}</Badge>
            </Card>
          </Link>
        ))}
      </div>
      {person.can_create_projects && <NewProject />}
      {deleted.length > 0 && <Deleted projects={deleted} />}
      {person.is_administrator && (
        <Card title="Invite someone to Wellspace">
          <p>They get their own account and can create projects.</p>
          <InviteForm
            invite={({ email }) => unwrap(api.POST('/api/studio/invitations', { body: { email } }))}
          />
        </Card>
      )}
    </Page>
  )
}

function NewProject() {
  const navigate = useNavigate()
  const create = useAction((name: string) => unwrap(api.POST('/api/studio/projects', { body: { name } })), {
    refresh: ['projects'],
    onDone: (project) => void navigate(`projects/${project.id}`),
  })
  return (
    <Card title="New project">
      <ErrorNotice error={create.error} />
      <NameForm label="Name" button="Create project" busy={create.busy} onSubmit={create.run} />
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
    <Card title="Deleted projects">
      <Notice>Deleted projects are erased for good after 30 days.</Notice>
      <ErrorNotice error={restore.error} />
      {projects.map((project) => (
        <div key={project.id} className="line">
          <span>
            {project.name}, deleted {formatTime(project.deleted_at)}
          </span>
          <Button
            size="small"
            disabled={restore.busy}
            onClick={() => {
              restore.run(project.id)
            }}
          >
            Bring back
          </Button>
        </div>
      ))}
    </Card>
  )
}
