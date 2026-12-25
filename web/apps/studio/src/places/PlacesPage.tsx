import { type StudioPlace, unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty, Notice } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, read } from '../data'
import { ErrorNotice, formatTime, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { ImportForm } from './ImportForm'

type Version = StudioPlace['versions'][number]

const STATES = {
  working: { kind: 'neutral', text: 'Being imported' },
  ready: { kind: 'success', text: 'Ready' },
  refused: { kind: 'warning', text: 'Needs a change' },
  failed: { kind: 'error', text: 'Failed' },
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
    <Page title="Places">
      {places.length === 0 && (
        <Empty title="No places yet">
          A place is where people leave their answers: an area on the official map, or your own 3D model.
        </Empty>
      )}
      {places.map((place) => (
        <PlaceCard key={place.id} place={place} />
      ))}
      {project.isOwner && (
        <Card title="New place">
          <ErrorNotice error={create.error} />
          <NameForm label="Name" button="Create place" busy={create.busy} onSubmit={create.run} />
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
            {importing ? 'Close' : 'New version'}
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
        <span>
          Version {version.number}, {formatTime(version.created_at)}
        </span>
        <Badge kind={kind}>{text}</Badge>
      </div>
      {version.problems.map((problem) => (
        <Notice key={problem.code} kind="error">
          {problem.message}
        </Notice>
      ))}
    </div>
  )
}
