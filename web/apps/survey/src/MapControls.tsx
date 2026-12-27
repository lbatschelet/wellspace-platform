import { type Floor, fromTheTop, type Survey, type Text } from '@wellspace/api'
import {
  IconButton,
  LoadingBar,
  LanguagePicker,
  Notice,
  ProjectName,
  Scale,
  Segments,
  Tray,
} from '@wellspace/design'

import { markerScale } from './markers'
import { NextStep } from './NextStep'
import { PointingStep } from './PointingStep'
import type { Answering } from './useAnswering'
import type { PlaceState } from './usePlace'
import type { Pointing } from './usePointing'
import { languageName, type Words } from './words'

export interface MapControlsProps {
  survey: Survey
  words: Words
  say: (text: Text) => string
  place: Omit<PlaceState, 'attach'>
  language: string
  onLanguage: (language: string) => void
  floor: Floor | null
  onFloor: (floor: Floor) => void
  answering: Answering
  pointing: Pointing | null
  /** Has not answered anything yet. */
  newHere: boolean
  /** Whether there is anything on the map that a legend explains. */
  legend: boolean
  onInfo: () => void
  /** Only where a device goes from person to person. */
  onNextPerson: (() => void) | undefined
}

/** Everything that floats above the 3D place. */
export function MapControls(props: MapControlsProps) {
  const { words, place, answering, pointing, newHere, legend, onNextPerson } = props
  if (!place.place && !place.failed)
    return (
      <>
        <div className="loading">
          <LoadingBar label={words.loading} part={place.progress} />
        </div>
        <Header {...props} />
      </>
    )
  return (
    <>
      <Header {...props} />
      <Floors {...props} />
      <footer className="controls-bottom">
        {pointing ? (
          <PointingStep {...{ words, pointing }} />
        ) : (
          <NextStep {...{ words, answering, newHere, onNextPerson }} ready={place.place !== null} />
        )}
        {legend && !pointing && answering.mode.kind !== 'confirming' && <Legend {...props} />}
      </footer>
      {place.failed && (
        <div className="problem">
          <Notice kind="error">{words.placeFailed}</Notice>
        </div>
      )}
    </>
  )
}

function Header({ survey, words, place, language, pointing, onLanguage, onInfo }: MapControlsProps) {
  const { name, slanted } = survey.project
  return (
    <header className="controls-top">
      <h1 className="title">
        <button type="button" title={words.toStart} onClick={place.showStart}>
          <ProjectName slanted={slanted}>{name.slice(slanted.length)}</ProjectName>
        </button>
      </h1>
      {/* Opening the info would close the question that waits for the spot. */}
      {!pointing && (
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
      )}
    </header>
  )
}

function Legend({ survey, say }: MapControlsProps) {
  const scale = markerScale(survey)
  if (!scale) return null
  const { question, low, high } = scale
  return (
    <Tray direction="column">
      <Scale label={say(question.label)} scale={survey.palette} low={say(low)} high={say(high)} />
    </Tray>
  )
}

function Floors({ survey, floor, onFloor, words, say }: MapControlsProps) {
  const floors = fromTheTop(survey.floors)
  if (!floor || floors.length < 2) return null
  return (
    <div className="floors">
      <Segments
        label={words.floors}
        direction="column"
        options={floors.map(({ key, name }) => ({ value: key, label: say(name) }))}
        value={floor.key}
        onChange={(value) => {
          floors.filter(({ key }) => key === value).forEach(onFloor)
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
