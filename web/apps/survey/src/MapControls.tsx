import type { Survey, Text } from '@wellspace/api'
import { Button, IconButton, LanguagePicker, Notice, Scale, Segments, Tray } from '@wellspace/design'
import type { Credit } from '@wellspace/viewer'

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
        <Legend {...props} />
        <Button
          kind={choosing ? 'normal' : 'primary'}
          icon={choosing ? 'close' : 'plus'}
          disabled={!place.place}
          onClick={() => {
            onChoosing(!choosing)
          }}
        >
          {choosing ? words.cancel : words.add}
        </Button>
        <Credits credits={place.place?.credits ?? []} />
      </footer>
      <Loading {...props} />
    </>
  )
}

function Header({ survey, words, say, place, language, onLanguage, onInfo }: MapControlsProps) {
  return (
    <header className="controls-top">
      <Tray>
        <button type="button" className="title" title={words.toStart} onClick={place.showStart}>
          {say(survey.title)}
        </button>
      </Tray>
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
    <div className="legend">
      <Scale label={say(label)} scale={survey.palette} low={say(low)} high={say(high)} />
    </div>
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

function Credits({ credits }: { credits: Credit[] }) {
  return (
    <small className="credits">
      {credits
        .map(({ text, data_date: date }) => [text, date?.slice(0, 4)].filter(Boolean).join(' '))
        .join(' · ')}
    </small>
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
