import { unwrap } from '@wellspace/api'
import { Button, Card, Table } from '@wellspace/design'
import { useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router'

import { api, read } from '../data'
import { usePerson } from '../Frame'
import { ErrorNotice, formatTime, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { InviteForm, type Role, RoleSelect } from './InviteForm'

const MEMBER = '/api/studio/projects/{project}/members/{member}'

export function PeoplePage() {
  const project = useProject()
  return (
    <Page title="People">
      <Members />
      {project.isOwner && <Invitations project={project.id} />}
    </Page>
  )
}

function Members() {
  const { id: project, isOwner } = useProject()
  const me = usePerson()
  const navigate = useNavigate()
  const { data: members } = useSuspenseQuery(read.members(project))
  const refresh = ['project', project]
  const change = useAction(
    ({ member, role }: { member: string; role: Role }) =>
      unwrap(api.PUT(MEMBER, { params: { path: { project, member } }, body: { role } })),
    { refresh },
  )
  const remove = useAction(
    async (member: string) => {
      await unwrap(api.DELETE(MEMBER, { params: { path: { project, member } } }))
      if (member === me.id) void navigate('/studio')
    },
    { refresh },
  )
  return (
    <Card>
      <ErrorNotice error={change.error ?? remove.error} />
      <Table label="People">
        <thead>
          <tr>
            <th>Name</th>
            <th>Email</th>
            <th>Role</th>
            <th aria-label="Actions" />
          </tr>
        </thead>
        <tbody>
          {members.map((member) => (
            <tr key={member.id}>
              <td>{member.name}</td>
              <td>{member.email}</td>
              <td>
                {isOwner ? (
                  <RoleSelect
                    label={`Role of ${member.name}`}
                    value={member.role}
                    onChange={(role) => {
                      change.run({ member: member.id, role })
                    }}
                  />
                ) : (
                  member.role
                )}
              </td>
              <td>
                {(isOwner || member.id === me.id) && (
                  <Button
                    size="small"
                    kind="danger"
                    onClick={() => {
                      remove.run(member.id)
                    }}
                  >
                    {member.id === me.id ? 'Leave' : 'Remove'}
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Card>
  )
}

function Invitations({ project }: { project: string }) {
  const { data: open = [] } = useQuery(read.invitations(project))
  const refresh = ['project', project]
  const path = '/api/studio/projects/{project}/invitations'
  const withdraw = useAction(
    (invitation: string) =>
      unwrap(api.DELETE(`${path}/{invitation}`, { params: { path: { project, invitation } } })),
    { refresh },
  )
  return (
    <Card title="Invite someone to this project">
      <InviteForm
        withRole
        refresh={refresh}
        invite={(body) => unwrap(api.POST(path, { params: { path: { project } }, body }))}
      />
      <ErrorNotice error={withdraw.error} />
      {open.map((invitation) => (
        <div key={invitation.id} className="line">
          <span>
            {invitation.email} as {invitation.role}, open until {formatTime(invitation.expires_at)}
          </span>
          <Button
            size="small"
            onClick={() => {
              withdraw.run(invitation.id)
            }}
          >
            Withdraw
          </Button>
        </div>
      ))}
    </Card>
  )
}
