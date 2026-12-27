import type { Question } from '@wellspace/api'

import { block } from './block/view'
import { choice } from './choice/view'
import { influence } from './influence/view'
import { photo } from './photo/view'
import { pictures } from './pictures/view'
import { ranking } from './ranking/view'
import { slider } from './slider/view'
import { spots } from './spots/view'
import { steps } from './steps/view'
import { text } from './text/view'
import type { QuestionType } from './types'
import { voice } from './voice/view'

type AnyType = QuestionType<Question, unknown>

/** Outside its own folder a type's draft is opaque: only the type itself can read it. */
function seal<Q extends Question, Draft>(type: QuestionType<Q, Draft>): AnyType {
  return type as unknown as AnyType
}

/** Every question type the server knows. The compiler complains when one is missing here. */
const TYPES: Record<Question['type'], AnyType> = {
  slider: seal(slider),
  steps: seal(steps),
  block: seal(block),
  choice: seal(choice),
  influence: seal(influence),
  pictures: seal(pictures),
  ranking: seal(ranking),
  spots: seal(spots),
  text: seal(text),
  photo: seal(photo),
  voice: seal(voice),
}

export function typeOf(question: Question): AnyType {
  return TYPES[question.type]
}
