import type { Question } from '@wellspace/api'

import { typeOf } from './registry'
import type { AnswerNames, AnswerScale, Say } from './types'

/** A stored answer in words, for lists and for reading other people's answers. */
export function describe(question: Question, value: unknown, say: Say, names: AnswerNames): string {
  return typeOf(question).describe(question, value, say, names)
}

/** The scale of a question. Null if its type has none, and then it cannot colour markers. */
export function scaleOf(question: Question): AnswerScale | null {
  return typeOf(question).scale?.(question) ?? null
}
