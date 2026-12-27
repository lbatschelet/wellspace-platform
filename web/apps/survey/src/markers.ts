import { type Floor, floorAt, type OthersAnswer, type Survey } from '@wellspace/api'
import { scaleColour } from '@wellspace/design'
import { scaleOf } from '@wellspace/questions'
import type { Marker, Position } from '@wellspace/viewer'

import { isOn } from './floors'
import type { Sent } from './outbox'
import type { Spot } from './useAnswering'
import type { Words } from './words'

const NO_VALUE = '#8b8f9c'

/** The question whose answer colours the markers, with its scale. */
export function markerScale(survey: Survey) {
  const question = survey.questions.find((entry) => entry.key === survey.marker_question)
  const scale = question && scaleOf(question)
  return scale ? { ...scale, question } : null
}

function colour(survey: Survey, value: unknown): string {
  const at = markerScale(survey)?.at(value) ?? null
  return at === null ? NO_VALUE : scaleColour(survey.palette, at)
}

function ownValue(survey: Survey, item: Sent): unknown {
  return item.body.answers.find((answer) => answer.question === survey.marker_question)?.value
}

/** Everyone's markers on the floor that is open. Own ones come from this device, so they show at once and only once. */
export function markers(
  survey: Survey,
  floor: Floor | null,
  others: readonly OthersAnswer[],
  own: readonly Sent[],
  words: Words,
): Marker[] {
  const mine = new Set(own.map((item) => item.id))
  return [
    ...others
      .filter((answer) => !mine.has(answer.id) && isOn(survey, floor, answer.floor))
      .map((answer) => ({
        id: answer.id,
        position: answer.position,
        color: colour(survey, answer.answers[survey.marker_question ?? '']),
        label: words.otherSpot,
      })),
    ...own
      .filter((item) => item.state !== 'refused' && isOn(survey, floor, item.body.floor))
      .map((item) => ({
        id: item.id,
        position: item.body.position,
        color: colour(survey, ownValue(survey, item)),
        label: words.mySpot,
        waiting: item.state === 'waiting' || item.needsApproval,
      })),
  ]
}

/** While one points at a spot: only the marker one talks about and the spots given so far, nobody else's. */
export function ownSpots(
  survey: Survey,
  floor: Floor | null,
  marker: Spot,
  spots: readonly Position[],
  words: Words,
): Marker[] {
  const given = spots.map((position, index) => ({
    id: `spot-${index}`,
    position,
    color: survey.project.field,
    label: words.spotsName.replace('{n}', String(index + 1)),
  }))
  return [
    ...(isOn(survey, floor, marker.floor)
      ? [{ id: 'marker', position: marker.position, color: NO_VALUE, label: words.mySpot }]
      : []),
    ...given.filter(({ position }) => isOn(survey, floor, floorAt(survey.floors, position)?.key)),
  ]
}
