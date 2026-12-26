import { type Project as ProjectDetails, unwrap } from '@wellspace/api'
import { Button, Card, ConfirmDialog, Switch } from '@wellspace/design'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { api } from '../data'
import { ErrorNotice, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { LookCard } from './LookCard'
import { t } from '../words'

type Settings = Pick<ProjectDetails, 'name' | 'reviewers_may_download' | 'look'>

const PROJECT = '/api/studio/projects/{project}'

export function SettingsPage() {
  const { id, name, reviewers_may_download, look, isOwner } = useProject()
  const params = { path: { project: id } }
  const change = useAction(
    (changes: Partial<Settings>) =>
      unwrap(api.PUT(PROJECT, { params, body: { name, reviewers_may_download, look, ...changes } })),
    { refresh: [] },
  )
  if (!isOwner)
    return (
      <Page title={t('Settings')}>
        <Card>{t('Only owners can change the settings of this project.')}</Card>
      </Page>
    )
  return (
    <Page title={t('Settings')}>
      <Card title={t('Project')}>
        <ErrorNotice error={change.error} />
        <NameForm
          key={name}
          label={t('Name')}
          button={t('Rename')}
          start={name}
          busy={change.busy}
          onSubmit={(next) => {
            // The old beginning may not fit the new name.
            const slanted = next.startsWith(look.slanted) ? look.slanted : ''
            change.run({ name: next, look: { ...look, slanted } })
          }}
        />
        <Switch
          label={t('Reviewers may download the answers')}
          checked={reviewers_may_download}
          disabled={change.busy}
          onChange={(on) => {
            change.run({ reviewers_may_download: on })
          }}
        />
      </Card>
      <LookCard
        key={look.slanted}
        name={name}
        look={look}
        busy={change.busy}
        onChange={(changed) => {
          change.run({ look: changed })
        }}
      />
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
    { refresh: [] },
  )
  return (
    <Card title={t('Delete project')}>
      <p>{t('Its surveys go offline at once. You can bring the project back for 30 days.')}</p>
      <ErrorNotice error={remove.error} />
      <div>
        <Button
          kind="danger"
          onClick={() => {
            setAsking(true)
          }}
        >
          {t('Delete project')}
        </Button>
      </div>
      {asking && (
        <ConfirmDialog
          title={t('Delete “{name}”?', { name })}
          confirmLabel={t('Delete project')}
          cancelLabel={t('Cancel')}
          onCancel={() => {
            setAsking(false)
          }}
          onConfirm={() => {
            setAsking(false)
            remove.run(undefined)
          }}
        >
          {t('All its surveys go offline now. After 30 days its answers are erased for good.')}
        </ConfirmDialog>
      )}
    </Card>
  )
}
