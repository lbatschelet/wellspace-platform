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
  sliderHint: t('Tap the scale where it fits for you.'),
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

/** Questions exactly as participants see them. What is entered here goes nowhere. */
export function Preview({ questions, writing }: PreviewProps) {
  const { look } = useProject()
  const [values, setValues] = useState<Record<string, unknown>>({})
  if (questions.length === 0) return null
  return (
    <Sheet label={t('Preview')} scheme={{ field: look.field, onField: look.on_field }}>
      {questions.map(({ question, required }) => (
        <QuestionField
          key={question.key}
          question={question}
          required={required}
          requiredLabel={t('required')}
          value={values[question.key] ?? typeOf(question).empty}
          onChange={(value) => {
            setValues((now) => ({ ...now, [question.key]: value }))
          }}
          say={(text) => textIn(text, writing.language, writing.defaultLanguage)}
          words={WORDS}
        />
      ))}
    </Sheet>
  )
}
