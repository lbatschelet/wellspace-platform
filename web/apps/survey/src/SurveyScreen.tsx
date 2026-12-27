import type { Floor, OthersAnswer, Survey, Text } from '@wellspace/api'
import { schemeStyle } from '@wellspace/design'
import { NOTHING } from '@wellspace/report'
import { type CSSProperties, useEffect, useMemo, useState } from 'react'

import type { Address } from './address'
import { AnswerDialog } from './AnswerDialog'
import { startFloor } from './floors'
import type { AppProps, Services } from './services'
import { ConsentDialog, DoneDialog, InfoDialog, ReadDialog, ReportDialog } from './dialogs'
import { MapControls, Status } from './MapControls'
import { markers, ownSpots } from './markers'
import type { Sent } from './outbox'
import { speaker, startLanguage } from './survey'
import { type Answering, type Mode, type Spot, useAnswering } from './useAnswering'
import { useOutbox } from './useOutbox'
import { type Shown, usePlace } from './usePlace'
import { type Pointing, usePointing } from './usePointing'
import { type Words, wordsOf } from './words'

export interface SurveyScreenProps {
  address: Address
  services: Services
  survey: Survey
  others: OthersAnswer[]
  onReady: AppProps['onReady']
  /** Only where a device goes from person to person. */
  onNextPerson: (() => void) | undefined
}

function useLanguage({ services: { device }, survey }: SurveyScreenProps) {
  const [language, setLanguage] = useState(() =>
    startLanguage(survey, device.read('language'), navigator.languages),
  )
  const title = speaker(survey, language)(survey.title)
  useEffect(() => {
    document.documentElement.lang = language
    document.title = title
    device.write('language', language)
  }, [device, language, title])
  return { language, setLanguage, words: wordsOf(survey, language), say: speaker(survey, language) }
}

function look({ project }: Survey): CSSProperties {
  return schemeStyle({ field: project.field, onField: project.on_field }) as CSSProperties
}

/** What the place shows, apart from the markers and the floor. */
function attention(mode: Mode, pointing: Pointing | null): Omit<Shown, 'markers' | 'floor'> {
  if (pointing) return { draft: pointing.at, closeUp: null, placing: true }
  const position = 'spot' in mode ? mode.spot.position : null
  return {
    draft: position,
    closeUp: position && { spot: position, coveredBelow: mode.kind !== 'confirming' },
    placing: mode.kind === 'choosing' || mode.kind === 'confirming',
  }
}

interface OnTheMap {
  floor: Floor | null
  sent: readonly Sent[]
  words: Words
  /** The one somebody is answering for. */
  spot: Spot | null
  pointing: Pointing | null
}

/** Everybody's markers, or while one points at a spot only what one has said oneself. */
function useMarkers({ survey, others }: SurveyScreenProps, { floor, sent, words, spot, pointing }: OnTheMap) {
  const all = useMemo(() => markers(survey, floor, others, sent, words), [survey, floor, others, sent, words])
  const spots = pointing?.others
  const own = useMemo(
    () => spot && spots && ownSpots(survey, floor, spot, spots, words),
    [survey, floor, spot, spots, words],
  )
  return { all, shown: own ?? all }
}

export function SurveyScreen(props: SurveyScreenProps) {
  const { address, services, survey, others, onReady, onNextPerson } = props
  const { language, setLanguage, words, say } = useLanguage(props)
  const { outbox, sent } = useOutbox(services, address.survey, onReady)
  const answering = useAnswering({ address, services, survey, outbox, language, words })
  const { mode, status } = answering
  const [floor, setFloor] = useState(() => startFloor(survey, address.station))
  const pointing = usePointing()
  const { all, shown: visible } = useMarkers(props, {
    floor,
    sent,
    words,
    spot: 'spot' in mode ? mode.spot : null,
    pointing: pointing.now,
  })
  const shown = { markers: visible, ...attention(mode, pointing.now), floor }
  const { attach, ...place } = usePlace(services.createViewer, survey, address.station, shown, {
    onPlace: (position) => {
      if (pointing.now) {
        answering.say(null)
        pointing.move(position)
      } else answering.choose({ position, floor: floor?.key ?? '' })
    },
    onOutside: () => {
      answering.say(words.outside)
    },
    onMarker: (id) => {
      // Reading would close the question that waits for the spot.
      if (!pointing.now) answering.open({ kind: 'reading', id })
    },
  })

  return (
    <main className="screen" data-scheme style={look(survey)}>
      <div ref={attach} className="place" role="application" aria-label={say(survey.title)} />
      <MapControls
        {...{ survey, words, say, place, language, floor }}
        onFloor={(next) => {
          setFloor(next)
          // The spot was on the other one.
          pointing.move(null)
          if (mode.kind === 'confirming') answering.open({ kind: 'choosing' })
        }}
        onLanguage={setLanguage}
        {...{ answering, onNextPerson }}
        pointing={pointing.now}
        newHere={sent.length === 0}
        legend={all.length > 0}
        onInfo={() => {
          answering.open({ kind: 'info' })
        }}
      />
      <Status
        text={mode.kind === 'done' ? null : status}
        closeLabel={words.close}
        onClose={() => {
          answering.say(null)
        }}
      />
      <Dialogs
        {...{ survey, words, say, answering, pointing, sent, others, onNextPerson }}
        kiosk={address.kiosk}
        api={services.api}
        language={language}
      />
    </main>
  )
}

interface DialogsProps {
  survey: Survey
  words: Words
  say: (text: Text) => string
  answering: Answering
  pointing: ReturnType<typeof usePointing>
  sent: readonly Sent[]
  others: OthersAnswer[]
  kiosk: boolean
  api: Services['api']
  language: string
  onNextPerson: (() => void) | undefined
}

function Dialogs(props: DialogsProps) {
  const { answering, pointing, sent, others, kiosk, api, language, onNextPerson, ...shared } = props
  const { mode, look } = answering
  // Stays here while the form is closed.
  const [written, onWrite] = useState(NOTHING)
  const close = () => {
    look()
  }
  switch (mode.kind) {
    case 'info':
      return (
        <InfoDialog
          {...shared}
          links={!kiosk}
          onClose={answering.closeInfo}
          onReport={() => {
            answering.open({ kind: 'report' })
          }}
        />
      )
    case 'report':
      return (
        <ReportDialog
          {...{ api, language, written, onWrite }}
          words={shared.words}
          onClose={() => {
            answering.open({ kind: 'info' })
          }}
        />
      )
    case 'consent':
      return (
        <ConsentDialog {...shared} onCancel={close} onAgree={() => void answering.begin(mode.spot, true)} />
      )
    case 'answering':
      return (
        <AnswerDialog
          {...shared}
          visit={mode.visit}
          known={mode.known}
          onCancel={close}
          textOnly={kiosk}
          pointAt={pointing.pointAt}
          pointing={pointing.now !== null}
          onSend={(answers, files) => void answering.send(mode.spot, mode.visit, answers, files)}
        />
      )
    case 'done':
      return (
        <DoneDialog
          words={shared.words}
          onAnother={() => {
            answering.open({ kind: 'choosing' })
          }}
          onDone={() => {
            look(onNextPerson ? null : shared.words.finished)
          }}
          onNextPerson={onNextPerson}
        >
          {answering.status}
        </DoneDialog>
      )
    case 'reading':
      return (
        <ReadDialog
          {...shared}
          own={sent.find((item) => item.id === mode.id)}
          other={others.find((item) => item.id === mode.id)}
          onClose={close}
          onWithdraw={answering.takeBack}
        />
      )
    default:
      return null
  }
}
