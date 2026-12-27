import { unwrap } from '@wellspace/api'
import { Button, Card, ConfirmDialog, Table } from '@wellspace/design'
import { useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { api, read } from '../data'
import { usePerson } from '../Frame'
import { ErrorNotice, formatTime, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { InviteForm, type Role, ROLES, RoleSelect } from './InviteForm'
import { t } from '../words'

const MEMBER = '/api/studio/projects/{project}/members/{member}'

export function PeoplePage() {
  const project = useProject()
  return (
    <Page title={t('People')}>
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
      if (member === me.id) await navigate('/studio')
    },
    // Everything: whoever leaves must not find the project in their list any more.
    { refresh: [] },
  )
  return (
    <Card>
      <ErrorNotice error={change.error ?? remove.error} />
      <Table label={t('People')}>
        <thead>
          <tr>
            <th>{t('Name')}</th>
            <th>{t('Email')}</th>
            <th>{t('Role')}</th>
            <th aria-label={t('Actions')} />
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
                    label={t('Role of {name}', { name: member.name })}
                    value={member.role}
                    onChange={(role) => {
                      change.run({ member: member.id, role })
                    }}
                  />
                ) : (
                  ROLES[member.role]
                )}
              </td>
              <td>
                {(isOwner || member.id === me.id) && (
                  <Removal
                    words={member.id === me.id ? LEAVING : removing(member.name)}
                    onConfirm={() => {
                      remove.run(member.id)
                    }}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Card>
  )
}

const LEAVING = {
  button: t('Leave'),
  title: t('Leave this project?'),
  consequence: t('You no longer see its surveys and answers until someone invites you again.'),
}

const removing = (name: string) => ({
  button: t('Remove'),
  title: t('Take {name} out of this project?', { name }),
  consequence: t('They no longer see its surveys and answers. You can invite them again at any time.'),
})

/** Asks first: nobody gets back in without a new invitation. */
function Removal({ words, onConfirm }: { words: typeof LEAVING; onConfirm: () => void }) {
  const [asking, setAsking] = useState(false)
  return (
    <>
      <Button
        size="small"
        onClick={() => {
          setAsking(true)
        }}
      >
        {words.button}
      </Button>
      {asking && (
        <ConfirmDialog
          title={words.title}
          confirmLabel={words.button}
          cancelLabel={t('Cancel')}
          onCancel={() => {
            setAsking(false)
          }}
          onConfirm={() => {
            setAsking(false)
            onConfirm()
          }}
        >
          {words.consequence}
        </ConfirmDialog>
      )}
    </>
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
    <Card title={t('Invite someone to this project')}>
      <InviteForm
        withRole
        refresh={refresh}
        invite={(body) => unwrap(api.POST(path, { params: { path: { project } }, body }))}
      />
      <ErrorNotice error={withdraw.error} />
      {open.map((invitation) => (
        <div key={invitation.id} className="line">
          <span>
            {t('{email} as {role}, open until {time}', {
              email: invitation.email,
              role: ROLES[invitation.role],
              time: formatTime(invitation.expires_at),
            })}
          </span>
          <Button
            size="small"
            onClick={() => {
              withdraw.run(invitation.id)
            }}
          >
            {t('Withdraw')}
          </Button>
        </div>
      ))}
    </Card>
  )
}
