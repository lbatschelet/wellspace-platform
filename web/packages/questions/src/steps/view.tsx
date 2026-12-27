import type { QuestionOf } from '@wellspace/api'

import { stepName } from '../scale/stepName'
import { ScaleSteps } from '../scale/ScaleSteps'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

/** Null while nothing is chosen. A step of null means “don't know”. */
type Draft = { step: string | null } | null

function View({ question, value, onChange, say }: ViewProps<QuestionOf<'steps'>, Draft>) {
  return (
    <ScaleSteps
      scale={question}
      value={value?.step}
      say={say}
      onChange={(step) => {
        onChange({ step })
      }}
    />
  )
}

export const steps: QuestionType<QuestionOf<'steps'>, Draft> = {
  begin: () => null,
  View,
  finish: (value) => (value === null ? SKIPPED : { state: 'answered', value }),
  describe: (question, value, say) => stepName(question, (value as NonNullable<Draft>).step, say),
  // Steps no longer offered keep their place, for the answers that name them.
  scale: ({ options }) => ({
    low: options.at(0)?.label ?? {},
    high: options.at(-1)?.label ?? {},
    named: true,
    at(value) {
      const place = options.findIndex(({ key }) => key === (value as Draft)?.step)
      return place < 0 ? null : place / Math.max(options.length - 1, 1)
    },
  }),
}
