import type { Question, Survey, Text } from '@wellspace/api'
import { Scale } from '@wellspace/design'
import { describe, scaleOf } from '@wellspace/questions'

import { markerScale } from './markers'

export interface AnswerSummaryProps {
  survey: Survey
  answers: Record<string, unknown>
  say: (text: Text) => string
}

/** Given answers, to read. */
export function AnswerSummary({ survey, answers, say }: AnswerSummaryProps) {
  const given = survey.questions.filter((question) => (answers[question.key] ?? null) !== null)
  return (
    <dl className="summary">
      {given.map((question) => (
        <div key={question.key}>
          <dt>{say(question.label)}</dt>
          <dd>
            <Value {...{ survey, question, say }} value={answers[question.key]} />
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Value(props: { survey: Survey; question: Question; value: unknown; say: (text: Text) => string }) {
  const { survey, question, value, say } = props
  const ends = scaleOf(question)
  const at = ends?.at(value) ?? null
  if (!ends || ends.named || at === null) {
    const { photo, spotsName, voice } = survey.words
    return describe(question, value, say, { photo: say(photo), spotsName: say(spotsName), voice: say(voice) })
  }
  const scale = question.key === markerScale(survey)?.question.key ? survey.palette : 'default'
  return <Scale label={say(question.label)} scale={scale} low={say(ends.low)} high={say(ends.high)} at={at} />
}
