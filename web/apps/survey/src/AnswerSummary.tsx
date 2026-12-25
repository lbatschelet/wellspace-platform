import type { Question, Survey, Text } from '@wellspace/api'
import { Scale } from '@wellspace/design'
import { describe } from '@wellspace/questions'

import { markerQuestion } from './markers'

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
  if (question.type !== 'slider' || typeof value !== 'number') return describe(question, value, say)
  const at = (value - question.min) / (question.max - question.min)
  const scale = question.key === markerQuestion(survey)?.key ? survey.palette : 'default'
  return (
    <Scale
      label={say(question.label)}
      scale={scale}
      low={say(question.low)}
      high={say(question.high)}
      at={at}
    />
  )
}
