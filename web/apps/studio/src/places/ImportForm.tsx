import { unwrap } from '@wellspace/api'
import { Button, Field, Segments, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { BoundaryMap } from './BoundaryMap'
import { ModelForm } from './ModelForm'
import type { Corner } from './tiles'
import { t } from '../words'

type Kind = 'area' | 'model' | 'plain'

const KINDS: { value: Kind; label: string }[] = [
  { value: 'area', label: t('Official 3D map') },
  { value: 'model', label: t('Own 3D model') },
  { value: 'plain', label: t('Outline only') },
]

export interface ImportFormProps {
  project: string
  place: string
  onDone: () => void
}

/** Three ways to make a place. */
export function ImportForm(props: ImportFormProps) {
  const [kind, setKind] = useState<Kind>('area')
  return (
    <div className="stack">
      <Segments label={t('Kind of place')} options={KINDS} value={kind} onChange={setKind} />
      {kind === 'model' ? <ModelForm {...props} /> : <AreaForm key={kind} {...props} kind={kind} />}
    </div>
  )
}

const ABOUT = {
  area: t('Draw the area on the map. Buildings, trees and ground come from swisstopo.'),
  plain: t('Draw the area on the map. Participants see only its outline, without a 3D model.'),
}

function AreaForm({ project, place, kind, onDone }: ImportFormProps & { kind: 'area' | 'plain' }) {
  const [boundary, setBoundary] = useState<Corner[]>([])
  const [credit, setCredit] = useState('')
  const start = useAction(
    () => {
      const task =
        kind === 'area'
          ? { kind, source: 'swisstopo', boundary }
          : { kind, boundary, credit: credit.trim(), height: 0 }
      return unwrap(
        api.POST('/api/studio/projects/{project}/places/{place}/imports', {
          params: { path: { project, place } },
          body: { task },
        }),
      )
    },
    { refresh: ['project', project], onDone },
  )
  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        start.run(undefined)
      }}
    >
      <p>{ABOUT[kind]}</p>
      <BoundaryMap boundary={boundary} onChange={setBoundary} />
      {kind === 'plain' && (
        <Field label={t('Credit')} help={t('Who drew this? Participants see it at the edge of the map.')}>
          <TextInput
            aria-label={t('Credit')}
            value={credit}
            onChange={(event) => {
              setCredit(event.target.value)
            }}
          />
        </Field>
      )}
      <ErrorNotice error={start.error} />
      <div>
        <Button
          type="submit"
          kind="primary"
          disabled={start.busy || boundary.length < 3 || (kind === 'plain' && !credit.trim())}
        >
          {t('Create this place')}
        </Button>
      </div>
    </form>
  )
}
