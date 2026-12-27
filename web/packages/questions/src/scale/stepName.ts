import type { QuestionOf } from '@wellspace/api'

import { labelOf } from '../labelOf'
import type { Say } from '../types'

/** A chosen step in words. Null is “don't know”. */
export function stepName(
  { options, unsure }: Pick<QuestionOf<'steps'>, 'options' | 'unsure'>,
  step: string | null,
  say: Say,
): string {
  return step === null ? say(unsure ?? {}) : labelOf(options, step, say)
}
