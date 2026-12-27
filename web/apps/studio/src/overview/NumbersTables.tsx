import type { DayNumbers, StationNumbers, SurveyDocument } from '@wellspace/api'
import { Table } from '@wellspace/design'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { nameOf } from '../editor/document'
import { t } from '../words'
import { formatDay } from './DaysChart'

interface Row {
  key: string
  name: ReactNode
  numbers: { begun: number; sent: number; answers: number }
}

function NumbersTable({ label, first, rows }: { label: string; first: string; rows: Row[] }) {
  return (
    <div className="numbers-table">
      <Table label={label}>
        <thead>
          <tr>
            <th>{first}</th>
            <th>{t('Visits begun')}</th>
            <th>{t('Visits with answers')}</th>
            <th>{t('Answers')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, name, numbers }) => (
            <tr key={key}>
              <th scope="row">{name}</th>
              <td>{numbers.begun}</td>
              <td>{numbers.sent}</td>
              <td>{numbers.answers}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    </div>
  )
}

/** The same as the chart, and the visits. The newest day comes first. */
export function DaysTable({ days }: { days: DayNumbers[] }) {
  const rows = days.map((numbers) => ({ key: numbers.day, name: formatDay(numbers.day), numbers }))
  return (
    <details>
      <summary>{t('All days as a table')}</summary>
      <NumbersTable label={t('Answers over time')} first={t('Day')} rows={rows.reverse()} />
    </details>
  )
}

const NOTHING = { begun: 0, sent: 0, answers: 0 }

/** Every station of the survey, also those nobody used, and those that are gone but have answers. */
export function StationsTable({ survey, stations }: { survey: SurveyDocument; stations: StationNumbers[] }) {
  const numbers = new Map(stations.map((entry) => [entry.station, entry]))
  const known = survey.stations.map(({ key, name }) => ({
    ...{ key, numbers: numbers.get(key) ?? NOTHING },
    name: <StationLink station={key}>{nameOf(name, survey.default_language, key)}</StationLink>,
  }))
  const gone = stations
    .filter(({ station }) => !survey.stations.some(({ key }) => key === station))
    .map((entry) => ({
      ...{ key: entry.station, numbers: entry },
      name: entry.station || <StationLink station="">{t('Without a station')}</StationLink>,
    }))
  return <NumbersTable label={t('Stations')} first={t('Station')} rows={[...known, ...gone]} />
}

function StationLink({ station, children }: { station: string; children: string }) {
  return <Link to={`answers?${new URLSearchParams({ station }).toString()}`}>{children}</Link>
}
