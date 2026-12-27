import type { Station, SurveyDocument } from '@wellspace/api'
import { Button, Card, IconButton, Select, Switch, Table } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'
import { useState } from 'react'
import { Link } from 'react-router'

import { NameForm } from '../ui/parts'
import { nameOf, newStation, replaced } from './document'
import { SpotDialog } from './SpotDialog'
import type { SectionProps } from './section'
import { usePlaces } from './usePlaces'
import { t } from '../words'

export function StationsSection({ survey, onChange, writing }: SectionProps) {
  return (
    <>
      <Card title={t('Stations')}>
        <p>
          {t(
            'A station is a spot with its own link and QR code, for example on a poster. The survey then opens looking at that spot.',
          )}
        </p>
        {!survey.place && <p>{t('Choose a place under “Place and display” first.')}</p>}
        <NameForm
          label={t('Name of a new station')}
          button={t('Add station')}
          busy={false}
          onSubmit={(name) => {
            onChange({ ...survey, stations: [...survey.stations, newStation(survey, name)] })
          }}
        />
      </Card>
      {survey.stations.length > 0 && <StationsTable {...{ survey, onChange, writing }} />}
    </>
  )
}

/** One line for each station, to go through many of them quickly. */
function StationsTable({ survey, onChange, writing }: SectionProps) {
  const change = (stations: Station[]) => {
    onChange({ ...survey, stations })
  }
  return (
    <Card
      title={t('All stations')}
      actions={
        <Link to="../qr-codes" relative="path">
          {t('Links and QR codes')}
        </Link>
      }
    >
      <div className="stations-table">
        <Table label={t('Stations')}>
          <thead>
            <tr>
              <th>{t('Name')}</th>
              <th>{t('Position')}</th>
              <th>{t('Questionnaire')}</th>
              <th>{t('State')}</th>
              <td />
            </tr>
          </thead>
          <tbody>
            {survey.stations.map((station) => (
              <StationRow
                key={station.key}
                {...{ survey, station, writing }}
                onChange={(changed) => {
                  change(replaced(survey.stations, changed))
                }}
                onDelete={() => {
                  change(survey.stations.filter((other) => other.key !== station.key))
                }}
              />
            ))}
          </tbody>
        </Table>
      </div>
    </Card>
  )
}

interface StationRowProps {
  survey: SurveyDocument
  station: Station
  writing: SectionProps['writing']
  onChange: (station: Station) => void
  onDelete: () => void
}

function StationRow({ survey, station, writing, onChange, onDelete }: StationRowProps) {
  return (
    <tr>
      <td>
        <LocalText
          label={t('Name')}
          text={station.name}
          writing={writing}
          onChange={(name) => {
            onChange({ ...station, name })
          }}
        />
      </td>
      <td>
        <PositionButton survey={survey} station={station} onChange={onChange} />
      </td>
      <td>
        <QuestionnaireChoice
          survey={survey}
          value={station.questionnaire ?? null}
          onChange={(questionnaire) => {
            onChange({ ...station, questionnaire })
          }}
        />
      </td>
      <td>
        <Switch
          label={t('In use')}
          checked={!station.retired}
          onChange={(used) => {
            onChange({ ...station, retired: !used })
          }}
        />
      </td>
      <td>
        <IconButton
          icon="trash"
          size="small"
          kind="quiet"
          label={t('Delete the station {name}', {
            name: nameOf(station.name, writing.defaultLanguage, station.key),
          })}
          onClick={onDelete}
        />
      </td>
    </tr>
  )
}

interface PositionButtonProps {
  survey: SurveyDocument
  station: Station
  onChange: (station: Station) => void
}

function PositionButton({ survey, station, onChange }: PositionButtonProps) {
  const [locating, setLocating] = useState(false)
  const place = usePlaces(survey.place).find((entry) => entry.id === survey.place)
  const close = () => {
    setLocating(false)
  }
  return (
    <>
      <Button
        size="small"
        icon="pin"
        disabled={!place}
        onClick={() => {
          setLocating(true)
        }}
      >
        {station.position ? t('Move the station') : t('Set the position')}
      </Button>
      {locating && place && (
        <SpotDialog
          place={place.url}
          floors={survey.floors}
          say={({ name, key }) => nameOf(name, survey.default_language, key)}
          start={station}
          onClose={close}
          onChoose={(spot) => {
            onChange({ ...station, ...spot })
            close()
          }}
        />
      )}
    </>
  )
}

interface QuestionnaireChoiceProps {
  survey: SurveyDocument
  value: string | null
  onChange: (value: string | null) => void
}

function QuestionnaireChoice({ survey, value, onChange }: QuestionnaireChoiceProps) {
  return (
    <Select
      aria-label={t('Questionnaire')}
      value={value ?? ''}
      onChange={(event) => {
        onChange(event.target.value || null)
      }}
    >
      <option value="">{t('Default questionnaire')}</option>
      {survey.questionnaires.map((entry) => (
        <option key={entry.key} value={entry.key}>
          {entry.name || entry.key}
        </option>
      ))}
    </Select>
  )
}
