import { unwrap } from '@wellspace/api'
import { Button, Card, ConfirmDialog, Switch } from '@wellspace/design'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { api } from '../data'
import { ErrorNotice, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'

const PROJECT = '/api/studio/projects/{project}'

export function SettingsPage() {
  const { id, name, reviewers_may_download: download, isOwner } = useProject()
  const params = { path: { project: id } }
  const change = useAction(
    (body: { name: string; reviewers_may_download: boolean }) => unwrap(api.PUT(PROJECT, { params, body })),
    { refresh: [] },
  )
  if (!isOwner)
    return (
      <Page title="Settings">
        <Card>Only owners can change the settings of this project.</Card>
      </Page>
    )
  return (
    <Page title="Settings">
      <Card title="Project">
        <ErrorNotice error={change.error} />
        <NameForm
          key={name}
          label="Name"
          button="Rename"
          start={name}
          busy={change.busy}
          onSubmit={(next) => {
            change.run({ name: next, reviewers_may_download: download })
          }}
        />
        <Switch
          label="Reviewers may download the answers"
          checked={download}
          disabled={change.busy}
          onChange={(on) => {
            change.run({ name, reviewers_may_download: on })
          }}
        />
      </Card>
      <DeleteProject id={id} name={name} />
    </Page>
  )
}

function DeleteProject({ id, name }: { id: string; name: string }) {
  const [asking, setAsking] = useState(false)
  const navigate = useNavigate()
  const remove = useAction(
    async () => {
      await unwrap(api.DELETE(PROJECT, { params: { path: { project: id } } }))
      await navigate('/studio')
    },
    { refresh: ['projects'] },
  )
  return (
    <Card title="Delete project">
      <p>Its surveys go offline at once. You can bring the project back for 30 days.</p>
      <ErrorNotice error={remove.error} />
      <div>
        <Button
          kind="danger"
          onClick={() => {
            setAsking(true)
          }}
        >
          Delete project
        </Button>
      </div>
      {asking && (
        <ConfirmDialog
          title={`Delete “${name}”?`}
          confirmLabel="Delete project"
          cancelLabel="Cancel"
          onCancel={() => {
            setAsking(false)
          }}
          onConfirm={() => {
            remove.run(undefined)
          }}
        >
          All its surveys go offline now. After 30 days its answers are erased for good.
        </ConfirmDialog>
      )}
    </Card>
  )
}
