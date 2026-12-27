import type { Position, Question } from '@wellspace/api'

import { typeOf } from './registry'
import type { AnswerNames, AnswerScale, Say } from './types'

/** A stored answer in words, for lists and for reading other people's answers. */
export function describe(question: Question, value: unknown, say: Say, names: AnswerNames): string {
  return typeOf(question).describe(question, value, say, names)
}

/** The spots that a stored answer points at, in the order in which `describe` numbers them. None if it was skipped. */
export function spotsOf(question: Question, value: unknown): readonly Position[] {
  return typeOf(question).spots?.(value) ?? []
}

/** The scale of a question. Null if its type has none, and then it cannot colour markers. */
export function scaleOf(question: Question): AnswerScale | null {
  return typeOf(question).scale?.(question) ?? null
}
