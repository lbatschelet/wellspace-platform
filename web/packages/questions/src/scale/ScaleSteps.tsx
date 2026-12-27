import type { QuestionOf } from '@wellspace/api'
import { Choice, ChoiceList } from '@wellspace/design'
import { useId } from 'react'

import type { Say } from '../types'

export interface ScaleStepsProps {
  scale: Pick<QuestionOf<'steps'>, 'options' | 'unsure'>
  /** Undefined while nothing is chosen. Null means “don't know”. */
  value: string | null | undefined
  onChange: (step: string | null) => void
  say: Say
}

/** The named steps of a scale below each other, and “don't know” apart from them. */
export function ScaleSteps({ scale, value, onChange, say }: ScaleStepsProps) {
  const name = useId()
  const choice = (step: string | null, label: string) => (
    <Choice
      key={step}
      kind="one"
      name={name}
      checked={value === step}
      onChange={() => {
        onChange(step)
      }}
    >
      {label}
    </Choice>
  )
  return (
    <>
      <ChoiceList inOrder>
        {scale.options.filter((option) => !option.retired).map(({ key, label }) => choice(key, say(label)))}
      </ChoiceList>
      {scale.unsure && <ChoiceList inOrder>{choice(null, say(scale.unsure))}</ChoiceList>}
    </>
  )
}
