import { type StudioPlace, unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty, Notice } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, read } from '../data'
import { ErrorNotice, formatTime, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { ImportForm } from './ImportForm'
import { explain, t } from '../words'

type Version = StudioPlace['versions'][number]

const STATES = {
  working: { kind: 'neutral', text: t('Being imported') },
  ready: { kind: 'success', text: t('Ready') },
  refused: { kind: 'warning', text: t('Needs a change') },
  failed: { kind: 'error', text: t('Failed') },
} as const

export function PlacesPage() {
  const project = useProject()
  const { data: places } = useSuspenseQuery(read.places(project.id))
  const create = useAction(
    (name: string) =>
      unwrap(
        api.POST('/api/studio/projects/{project}/places', {
          params: { path: { project: project.id } },
          body: { name },
        }),
      ),
    { refresh: ['project', project.id] },
  )
  return (
    <Page title={t('Places')}>
      {places.length === 0 && (
        <Empty title={t('No places yet')}>
          {t(
            'A place is where people leave their answers: an area on the official map, or your own 3D model.',
          )}
        </Empty>
      )}
      {places.map((place) => (
        <PlaceCard key={place.id} place={place} />
      ))}
      {project.isOwner && (
        <Card title={t('New place')}>
          <ErrorNotice error={create.error} />
          <NameForm
            label={t('Name')}
            button={t('Create place')}
            busy={create.busy}
            onSubmit={create.attempt}
          />
        </Card>
      )}
    </Page>
  )
}

function PlaceCard({ place }: { place: StudioPlace }) {
  const { id: project, isOwner } = useProject()
  const [importing, setImporting] = useState(place.versions.length === 0)
  return (
    <Card
      title={place.name}
      actions={
        isOwner && (
          <Button
            size="small"
            onClick={() => {
              setImporting(!importing)
            }}
          >
            {importing ? t('Close') : t('New version')}
          </Button>
        )
      }
    >
      {place.versions.map((version) => (
        <VersionLine key={version.id} version={version} />
      ))}
      {importing && isOwner && (
        <ImportForm
          project={project}
          place={place.id}
          onDone={() => {
            setImporting(false)
          }}
        />
      )}
    </Card>
  )
}

function VersionLine({ version }: { version: Version }) {
  const { kind, text } = STATES[version.state]
  return (
    <div>
      <div className="line">
        <span>{t('Version {n}, {time}', { n: version.number, time: formatTime(version.created_at) })}</span>
        <Badge kind={kind}>{text}</Badge>
      </div>
      {version.problems.map((problem) => (
        <Notice key={problem.code} kind="error">
          {explain(problem)}
        </Notice>
      ))}
    </div>
  )
}
