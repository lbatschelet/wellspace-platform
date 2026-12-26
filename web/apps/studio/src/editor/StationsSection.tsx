import type { Station, SurveyDocument } from '@wellspace/api'
import { Button, Card, Field, Select, Switch } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'
import type { Position } from '@wellspace/viewer'
import { useState } from 'react'
import { renderSVG } from 'uqr'

import { NameForm } from '../ui/parts'
import { nameOf, newStation, replaced } from './document'
import { SpotDialog } from './SpotDialog'
import type { SectionProps } from './section'
import { usePlaces } from './usePlaces'
import { t } from '../words'

export function StationsSection({ survey, onChange, writing, address }: SectionProps) {
  return (
    <>
      <Card title={t('Stations')}>
        <p>
          {t(
            'A station is a spot with its own link and QR code, for example on a poster. The survey then opens looking at that spot.',
          )}
        </p>
        <NameForm
          label={t('Name of a new station')}
          button={t('Add station')}
          busy={false}
          onSubmit={(name) => {
            onChange({ ...survey, stations: [...survey.stations, newStation(survey, name)] })
          }}
        />
      </Card>
      {survey.stations.map((station) => (
        <StationCard
          key={station.key}
          {...{ survey, station, writing, address }}
          onChange={(changed) => {
            onChange({ ...survey, stations: replaced(survey.stations, changed) })
          }}
          onDelete={() => {
            onChange({ ...survey, stations: survey.stations.filter((other) => other.key !== station.key) })
          }}
        />
      ))}
    </>
  )
}

interface StationCardProps {
  survey: SurveyDocument
  station: Station
  writing: SectionProps['writing']
  address: string
  onChange: (station: Station) => void
  onDelete: () => void
}

function StationCard({ survey, station, writing, address, onChange, onDelete }: StationCardProps) {
  const [locating, setLocating] = useState(false)
  const place = usePlaces().find((entry) => entry.id === survey.place)
  const position = station.position ?? null
  return (
    <Card
      title={nameOf(station.name, writing.defaultLanguage, station.key)}
      actions={
        <Button size="small" kind="danger" onClick={onDelete}>
          {t('Delete')}
        </Button>
      }
    >
      <LocalText
        label={t('Name')}
        text={station.name}
        writing={writing}
        onChange={(name) => {
          onChange({ ...station, name })
        }}
      />
      <PositionLine
        position={position}
        hasPlace={place !== undefined}
        onLocate={() => {
          setLocating(true)
        }}
      />
      <QuestionnaireChoice
        survey={survey}
        value={station.questionnaire ?? null}
        onChange={(questionnaire) => {
          onChange({ ...station, questionnaire })
        }}
      />
      <Links path={`${address}/${station.key}`} />
      <Switch
        label={t('Retired: its link no longer works')}
        checked={station.retired}
        onChange={(retired) => {
          onChange({ ...station, retired })
        }}
      />
      {locating && place && (
        <SpotDialog
          place={place.url}
          start={station}
          onClose={() => {
            setLocating(false)
          }}
          onChoose={(spot) => {
            onChange({ ...station, ...spot })
            setLocating(false)
          }}
        />
      )}
    </Card>
  )
}

interface PositionLineProps {
  position: Position | null
  hasPlace: boolean
  onLocate: () => void
}

function PositionLine({ position, hasPlace, onLocate }: PositionLineProps) {
  return (
    <>
      <div className="line">
        <span>
          {position ? `${Math.round(position.e)} / ${Math.round(position.n)}` : t('No position yet')}
        </span>
        <Button disabled={!hasPlace} onClick={onLocate}>
          {position ? t('Move the station') : t('Set the position')}
        </Button>
      </div>
      {!hasPlace && <p>{t('Choose a place under “Place and display” first.')}</p>}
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
    <Field label={t('Questionnaire')}>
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
    </Field>
  )
}

/** The links work once the station has been published. */
function Links({ path }: { path: string }) {
  const phone = `${window.location.origin}/s/${path}`
  const picture = `data:image/svg+xml,${encodeURIComponent(renderSVG(phone))}`
  return (
    <div className="station-links">
      <img src={picture} alt={t('QR code for {address}', { address: phone })} width={96} height={96} />
      <div>
        <p>
          {t('For phones:')} <a href={phone}>{phone}</a>
        </p>
        <p>
          {t('For a tablet that goes from person to person:')}{' '}
          <a href={`/kiosk/${path}`}>{`${window.location.origin}/kiosk/${path}`}</a>
        </p>
        <a href={picture} download={`${path.replace('/', '-')}.svg`}>
          {t('Download QR code')}
        </a>
      </div>
    </div>
  )
}
