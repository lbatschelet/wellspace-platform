import type { OthersAnswer, Survey } from '@wellspace/api'
import { scaleColour } from '@wellspace/design'
import type { Marker } from '@wellspace/viewer'

import type { Sent } from './outbox'
import type { Words } from './words'

const NO_VALUE = '#8b8f9c'

export function markerQuestion(survey: Survey) {
  const question = survey.questions.find((entry) => entry.key === survey.marker_question)
  return question?.type === 'slider' ? question : null
}

function colour(survey: Survey, value: unknown): string {
  const question = markerQuestion(survey)
  if (!question || typeof value !== 'number') return NO_VALUE
  return scaleColour(survey.palette, (value - question.min) / (question.max - question.min))
}

function ownValue(survey: Survey, item: Sent): unknown {
  return item.body.answers.find((answer) => answer.question === survey.marker_question)?.value
}

/** Everyone's markers. Own ones come from this device, so they show at once and only once. */
export function markers(
  survey: Survey,
  others: readonly OthersAnswer[],
  own: readonly Sent[],
  words: Words,
): Marker[] {
  const mine = new Set(own.map((item) => item.id))
  return [
    ...others
      .filter((answer) => !mine.has(answer.id))
      .map((answer) => ({
        id: answer.id,
        position: answer.position,
        color: colour(survey, answer.answers[survey.marker_question ?? '']),
        label: words.otherSpot,
      })),
    ...own
      .filter((item) => item.state !== 'refused')
      .map((item) => ({
        id: item.id,
        position: item.body.position,
        color: colour(survey, ownValue(survey, item)),
        label: words.mySpot,
        waiting: item.state === 'waiting' || item.needsApproval,
      })),
  ]
}
