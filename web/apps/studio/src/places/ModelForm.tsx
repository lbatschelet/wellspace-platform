import { unwrap } from '@wellspace/api'
import { Button, Field, Notice, Select, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import type { ImportFormProps } from './importing'
import { complete, EMPTY_POINT, FIELDS, type PointTexts } from './points'
import { t } from '../words'

/** The server refuses more. Said before the upload, because that takes minutes. */
const MOST_MB = 100

/** Uploads an own model and says where in Switzerland it stands. */
export function ModelForm({ project, place, onDone }: ImportFormProps) {
  const [file, setFile] = useState<File | null>(null)
  const [upAxis, setUpAxis] = useState('y')
  const [credit, setCredit] = useState('')
  const [points, setPoints] = useState<PointTexts[]>([EMPTY_POINT, EMPTY_POINT, EMPTY_POINT])
  const located = complete(points)
  const tooLarge = (file?.size ?? 0) > MOST_MB * 1_000_000
  const start = useAction(
    (upload: { file: File; task: string }) =>
      unwrap(
        api.POST('/api/studio/projects/{project}/places/{place}/models', {
          params: { path: { project, place } },
          // The generated types describe a file as text.
          body: upload as unknown as { file: string; task: string },
          bodySerializer: () => {
            const form = new FormData()
            form.set('task', upload.task)
            form.set('file', upload.file)
            return form
          },
        }),
      ),
    { refresh: ['project', project], onDone },
  )
  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        if (!file || !located) return
        const task = { kind: 'model', up_axis: upAxis, reference_points: located, credit: credit.trim() }
        start.run({ file, task: JSON.stringify(task) })
      }}
    >
      <FileField tooLarge={tooLarge} onChange={setFile} />
      <Field label={t('Which way is up in the model?')} help={t('GLB files normally have Y pointing up.')}>
        <Select
          aria-label={t('Which way is up in the model?')}
          value={upAxis}
          onChange={(event) => {
            setUpAxis(event.target.value)
          }}
        >
          <option value="y">Y</option>
          <option value="z">Z</option>
        </Select>
      </Field>
      <PointsTable points={points} onChange={setPoints} />
      <Field
        label={t('Credit')}
        help={t('Who made the model? Participants see it at the edge of the 3D view.')}
      >
        <TextInput
          aria-label={t('Credit')}
          value={credit}
          onChange={(event) => {
            setCredit(event.target.value)
          }}
        />
      </Field>
      <ErrorNotice error={start.error} />
      <div>
        <Button
          type="submit"
          kind="primary"
          disabled={start.busy || !file || tooLarge || !located || !credit.trim()}
        >
          {t('Upload the model')}
        </Button>
      </div>
    </form>
  )
}

function FileField(props: { tooLarge: boolean; onChange: (file: File | null) => void }) {
  const most = MOST_MB
  return (
    <>
      <Field
        label={t('Model')}
        help={t('A GLB file of at most {most} MB. Most 3D programs export it as “glTF binary”.', { most })}
      >
        <input
          type="file"
          aria-label={t('Model')}
          accept=".glb,model/gltf-binary"
          onChange={(event) => {
            props.onChange(event.target.files?.[0] ?? null)
          }}
        />
      </Field>
      {props.tooLarge && (
        <Notice kind="error">
          {t('The model is larger than {most} MB. Export it with fewer details.', { most })}
        </Notice>
      )}
    </>
  )
}

function PointsTable(props: { points: PointTexts[]; onChange: (points: PointTexts[]) => void }) {
  const { points, onChange } = props
  return (
    <Field
      label={t('The same three spots in the model and in Switzerland')}
      help={t(
        'Choose spots far apart, such as corners of a building. You can read Swiss coordinates on map.geo.admin.ch with a right click.',
      )}
    >
      {points.map((point, row) => (
        <div key={row} className="point-row">
          {FIELDS.map(({ key, label }) => (
            <TextInput
              key={key}
              inputMode="decimal"
              aria-label={t('Spot {n}, {field}', { n: row + 1, field: label })}
              placeholder={label}
              value={point[key]}
              onChange={(event) => {
                const changed = { ...point, [key]: event.target.value }
                onChange(points.map((entry, index) => (index === row ? changed : entry)))
              }}
            />
          ))}
        </div>
      ))}
    </Field>
  )
}
