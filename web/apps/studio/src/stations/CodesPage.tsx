import type { StudioSurvey } from '@wellspace/api'
import { Button, Notice, Segments } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { read } from '../data'
import { nameOf } from '../editor/document'
import { useProject } from '../ui/parts'
import { SurveyFrame } from '../ui/SurveyFrame'
import { t } from '../words'
import { CodeCard, type Entry } from './CodeCard'

type Size = 'small' | 'large'

const SIZES: { value: Size; label: string }[] = [
  { value: 'small', label: t('Several on a sheet') },
  { value: 'large', label: t('One on each sheet') },
]

/** The survey as a whole, and every station whose link works. */
function entriesOf({ key, document }: StudioSurvey): Entry[] {
  const used = document.stations.filter((station) => !station.retired)
  return [
    { path: key, station: null },
    ...used.map((station) => ({
      path: `${key}/${station.key}`,
      station: nameOf(station.name, document.default_language, station.key),
    })),
  ]
}

/** All links and QR codes of a survey: to copy, to save, and to print those that are chosen. */
export function CodesPage() {
  const project = useProject()
  const { survey: id = '' } = useParams()
  const { data: survey } = useSuspenseQuery(read.survey(project.id, id))
  const [size, setSize] = useState<Size>('small')
  const entries = entriesOf(survey)
  // Whoever has stations rarely puts up the code that belongs to none.
  const [left, setLeft] = useState<ReadonlySet<string>>(new Set(entries.length > 1 ? [survey.key] : []))
  const latest = survey.published.at(-1)
  const title = nameOf(survey.document.title, survey.document.default_language, survey.key)
  return (
    <SurveyFrame
      survey={survey}
      document={survey.document}
      links={
        <>
          <Link to=".." relative="path">
            {t('Overview')}
          </Link>
          <Link to="../edit" relative="path">
            {t('Edit survey')}
          </Link>
        </>
      }
    >
      {(!latest || latest.changed) && (
        <Notice kind="warning">
          {t('What you changed since publishing works only once you publish it.')}
        </Notice>
      )}
      <div className="editor-bar codes-bar">
        <Segments label={t('Size when printed')} options={SIZES} value={size} onChange={setSize} />
        <Button
          kind="primary"
          disabled={left.size === entries.length}
          onClick={() => {
            window.print()
          }}
        >
          {t('Print the chosen ones')}
        </Button>
      </div>
      <div className="codes" data-size={size}>
        {entries.map((entry) => (
          <CodeCard
            key={entry.path}
            entry={entry}
            title={title}
            chosen={!left.has(entry.path)}
            onChoose={() => {
              const next = new Set(left)
              if (!next.delete(entry.path)) next.add(entry.path)
              setLeft(next)
            }}
          />
        ))}
      </div>
    </SurveyFrame>
  )
}
