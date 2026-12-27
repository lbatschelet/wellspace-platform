import type { Overview, StudioSurvey } from '@wellspace/api'
import { Card, Empty } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'

import { read } from '../data'
import { useProject } from '../ui/parts'
import { SurveyFrame } from '../ui/SurveyFrame'
import { t } from '../words'
import { spans, swissToday } from './days'
import { DaysChart } from './DaysChart'
import { DaysTable, StationsTable } from './NumbersTables'
import { ToDo } from './ToDo'

/** Where a survey begins in the studio: what came in, and what is still to be done. */
export function OverviewPage() {
  const project = useProject()
  const { survey: id = '' } = useParams()
  const { data: survey } = useSuspenseQuery(read.survey(project.id, id))
  const { data: overview } = useSuspenseQuery(read.overview(project.id, id))
  return (
    <SurveyFrame
      survey={survey}
      document={survey.document}
      links={
        <>
          <Link to="edit">{t('Edit survey')}</Link>
          <Link to="answers">{t('See answers')}</Link>
          <Link to="qr-codes">{t('Links and QR codes')}</Link>
        </>
      }
    >
      <ToDo project={project.id} survey={survey} waiting={overview.shelves.waiting} />
      <Numbers {...{ survey, overview }} />
    </SurveyFrame>
  )
}

function Numbers({ survey, overview }: { survey: StudioSurvey; overview: Overview }) {
  const { days, stations, shelves } = overview
  const last = days.at(-1)
  if (!last) {
    return <Empty title={t('Nothing came in yet')}>{t('Here you will see the answers per day.')}</Empty>
  }
  // An open survey may get answers today. The days after a closed one say nothing.
  const bars = spans(days, survey.open ? swissToday() : last.day)
  const total = (of: 'begun' | 'sent') => stations.reduce((sum, station) => sum + station[of], 0)
  const [begun, sent] = [total('begun'), total('sent')]
  return (
    <>
      <dl className="figures">
        <Figure label={t('Answers')} value={shelves.all} />
        <Figure label={t('Visits begun')} value={begun} />
        <Figure label={t('Visits with answers')} value={sent} />
      </dl>
      <Card title={t('Answers over time')}>
        {bars.length > 0 && <DaysChart spans={bars} />}
        <DaysTable days={days} />
      </Card>
      {(survey.document.stations.length > 0 || stations.length > 1) && (
        <Card title={t('Stations')}>
          <StationsTable survey={survey.document} stations={stations} />
        </Card>
      )}
    </>
  )
}

function Figure({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}
