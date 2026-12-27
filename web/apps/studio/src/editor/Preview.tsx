import { type Question, textIn } from '@wellspace/api'
import { Sheet } from '@wellspace/design'
import { QuestionField, typeOf } from '@wellspace/questions'
import type { Writing } from '@wellspace/questions/editors'
import { useState } from 'react'

import { useProject } from '../ui/parts'
import { t } from '../words'

export interface PreviewProps {
  questions: { question: Question; required: boolean }[]
  writing: Writing
}

const WORDS = {
  noNames: t('Please do not write any names.'),
  otherText: t('Please specify'),
  photo: t('Photo'),
  photoChoose: t('Choose a picture'),
  photoFailed: t('This picture cannot be read. Please try another one.'),
  photoHint: t('Please show no faces and write no names.'),
  photoReading: t('Preparing the photo …'),
  photoRemove: t('Remove photo'),
  photoTake: t('Take a photo'),
  photoWords: t('Write something, also without a photo'),
  rankingHint: t('Tap {n} answers one after the other, place 1 first. Tap again to take one back.'),
  rankingPlace: t('Place {n}'),
  sliderHint: t('Tap the scale'),
  spotsAnother: t('Point at another spot'),
  spotsMost: t('You can point at up to {n} spots.'),
  spotsName: t('Spot {n}'),
  spotsPoint: t('Point at a spot on the map'),
  spotsRemove: t('Remove spot {n}'),
  spotsWhy: t('Why this spot?'),
  voice: t('Voice memo'),
  voiceDenied: t('The microphone is blocked. Allow it in the browser, or write instead.'),
  voiceFailed: t('The recording did not work. Please try again, or write instead.'),
  voiceHint: t('Please say no names, and do not record other people talking.'),
  voiceRecord: t('Record'),
  voiceRemove: t('Remove recording'),
  voiceRunning: t('Finish the recording first.'),
  voiceStop: t('Stop recording'),
  voiceWords: t('Write something, also without a recording'),
}

/** There is no map here. What follows is shown as if somebody had pointed at a spot. */
const pretend = () => Promise.resolve({ e: 2_600_000, n: 1_200_000, h: 0 })

interface AskedProps {
  question: Question
  required: boolean
  writing: Writing
}

function Asked({ question, required, writing }: AskedProps) {
  const { begin, parts } = typeOf(question)
  const [value, setValue] = useState(() => begin(question))
  return Array.from({ length: parts?.count(question) ?? 1 }, (_, part) => (
    <QuestionField
      key={part}
      {...{ question, required, value, part }}
      requiredLabel={t('required')}
      onChange={setValue}
      say={(text) => textIn(text, writing.language, writing.defaultLanguage)}
      words={WORDS}
      pointAt={pretend}
    />
  ))
}

/** Questions exactly as participants see them. What is entered here goes nowhere. */
export function Preview({ questions, writing }: PreviewProps) {
  const { look } = useProject()
  if (questions.length === 0) return null
  return (
    <Sheet label={t('Preview')} scheme={{ field: look.field, onField: look.on_field }}>
      {questions.map((entry) => (
        <Asked key={entry.question.key} writing={writing} {...entry} />
      ))}
    </Sheet>
  )
}
