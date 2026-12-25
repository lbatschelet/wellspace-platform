import type { Survey, Text } from '@wellspace/api'
import {
  Button,
  IconButton,
  LanguagePicker,
  Notice,
  ProjectName,
  Scale,
  Segments,
  Tray,
} from '@wellspace/design'

import { markerQuestion } from './markers'
import type { PlaceState } from './usePlace'
import { languageName, type Words } from './words'

export interface MapControlsProps {
  survey: Survey
  words: Words
  say: (text: Text) => string
  place: Omit<PlaceState, 'attach'>
  language: string
  onLanguage: (language: string) => void
  floor: number | null
  onFloor: (floor: number | null) => void
  choosing: boolean
  onChoosing: (on: boolean) => void
  onInfo: () => void
}

/** Everything that floats above the 3D place. */
export function MapControls(props: MapControlsProps) {
  const { words, place, choosing, onChoosing } = props
  return (
    <>
      <Header {...props} />
      <Floors {...props} />
      <footer className="controls-bottom">
        <Button
          kind={choosing ? 'normal' : 'primary'}
          size="large"
          icon={choosing ? 'close' : 'pinAdd'}
          disabled={!place.place}
          onClick={() => {
            onChoosing(!choosing)
          }}
        >
          {choosing ? words.cancel : words.add}
        </Button>
        <Legend {...props} />
      </footer>
      <Loading {...props} />
    </>
  )
}

function Header({ survey, words, place, language, onLanguage, onInfo }: MapControlsProps) {
  const { name, slanted } = survey.project
  return (
    <header className="controls-top">
      <h1 className="title">
        <button type="button" title={words.toStart} onClick={place.showStart}>
          <ProjectName slanted={slanted}>{name.slice(slanted.length)}</ProjectName>
        </button>
      </h1>
      <Tray>
        {survey.languages.length > 1 && (
          <LanguagePicker
            label={words.language}
            languages={survey.languages.map((code) => ({ code, name: languageName(code) }))}
            value={language}
            onChange={onLanguage}
          />
        )}
        <IconButton icon="info" kind="quiet" label={words.info} onClick={onInfo} />
      </Tray>
    </header>
  )
}

function Legend({ survey, say }: MapControlsProps) {
  const question = markerQuestion(survey)
  if (!question) return null
  const { label, low, high } = question
  return (
    <Tray direction="column">
      <Scale label={say(label)} scale={survey.palette} low={say(low)} high={say(high)} />
    </Tray>
  )
}

function Loading({ place, words }: MapControlsProps) {
  if (place.place) return null
  return (
    <div className="loading">
      {place.failed ? <Notice kind="error">{words.placeFailed}</Notice> : <Notice>{words.loading}</Notice>}
    </div>
  )
}

function Floors({ place, floor, onFloor, words }: MapControlsProps) {
  const floors = place.place?.floors ?? []
  if (floors.length < 2) return null
  const options = floors.map(({ name }, index) => ({ value: String(index), label: name })).reverse()
  return (
    <div className="floors">
      <Segments
        label={words.floors}
        direction="column"
        options={options}
        value={String(floor ?? floors.length - 1)}
        onChange={(value) => {
          onFloor(Number(value))
        }}
      />
    </div>
  )
}

export interface StatusProps {
  text: string | null
  closeLabel: string
  onClose: () => void
}

/** What just happened, or what to do next. */
export function Status({ text, closeLabel, onClose }: StatusProps) {
  return (
    <div className="status" aria-live="polite">
      {text && (
        <Tray>
          <span>{text}</span>
          <IconButton icon="close" kind="quiet" size="small" label={closeLabel} onClick={onClose} />
        </Tray>
      )}
    </div>
  )
}
