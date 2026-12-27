import type { QuestionOf } from '@wellspace/api'
import { Choice, ChoiceList } from '@wellspace/design'
import { useId } from 'react'

import { labelOf } from '../labelOf'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

/** Null while nothing is chosen. A step of null means “don't know”. */
type Draft = { step: string | null } | null

function View({ question, value, onChange, say }: ViewProps<QuestionOf<'steps'>, Draft>) {
  const name = useId()
  const choice = (step: string | null, label: string) => (
    <Choice
      key={step}
      kind="one"
      name={name}
      checked={value?.step === step}
      onChange={() => {
        onChange({ step })
      }}
    >
      {label}
    </Choice>
  )
  return (
    <>
      <ChoiceList inOrder>
        {question.options
          .filter((option) => !option.retired)
          .map(({ key, label }) => choice(key, say(label)))}
      </ChoiceList>
      {question.unsure && <ChoiceList inOrder>{choice(null, say(question.unsure))}</ChoiceList>}
    </>
  )
}

export const steps: QuestionType<QuestionOf<'steps'>, Draft> = {
  begin: () => null,
  View,
  finish: (value) => (value === null ? SKIPPED : { state: 'answered', value }),
  describe({ options, unsure }, value, say) {
    const { step } = value as NonNullable<Draft>
    return step === null ? say(unsure ?? {}) : labelOf(options, step, say)
  },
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
