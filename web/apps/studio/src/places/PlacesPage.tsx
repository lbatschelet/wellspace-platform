import { type StudioPlace, unwrap } from '@wellspace/api'
import { Badge, Button, Card, Empty, Notice } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, read } from '../data'
import { ErrorNotice, formatTime, NameForm, Page, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { ImportForm } from './ImportForm'
import { PlaceChanges } from './PlaceChanges'
import { PlaceDialog } from './PlaceDialog'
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
      {[...places.filter(({ retired }) => !retired), ...places.filter(({ retired }) => retired)].map(
        (place) => (
          <PlaceCard key={place.id} place={place} />
        ),
      )}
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
  const { retired } = place
  const mayImport = isOwner && !retired
  return (
    <Card
      title={place.name}
      actions={
        <div className="line">
          {retired && <Badge kind="warning">{t('Retired')}</Badge>}
          {mayImport && (
            <Button
              size="small"
              onClick={() => {
                setImporting(!importing)
              }}
            >
              {importing ? t('Close') : t('New version')}
            </Button>
          )}
        </div>
      }
    >
      {place.versions.map((version) => (
        <VersionLine key={version.id} name={place.name} version={version} />
      ))}
      {importing && mayImport && (
        <ImportForm
          project={project}
          place={place.id}
          onDone={() => {
            setImporting(false)
          }}
        />
      )}
      {isOwner && <PlaceChanges place={place} />}
    </Card>
  )
}

function VersionLine({ name, version }: { name: string; version: Version }) {
  const { kind, text } = STATES[version.state]
  const [looking, setLooking] = useState(false)
  return (
    <div>
      <div className="line">
        <span>{t('Version {n}, {time}', { n: version.number, time: formatTime(version.created_at) })}</span>
        <Badge kind={kind}>{text}</Badge>
        {version.url && (
          <Button
            size="small"
            aria-label={t('Look at version {n}', { n: version.number })}
            onClick={() => {
              setLooking(true)
            }}
          >
            {t('Look at it')}
          </Button>
        )}
      </div>
      {looking && version.url && (
        <PlaceDialog
          name={name}
          address={version.url}
          onClose={() => {
            setLooking(false)
          }}
        />
      )}
      {version.problems.map((problem) => (
        <Notice key={problem.code} kind="error">
          {explain(problem)}
        </Notice>
      ))}
    </div>
  )
}
