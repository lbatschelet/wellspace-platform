import type { QuestionOf } from '@wellspace/api'
import { Slider } from '@wellspace/design'

import type { QuestionType, ViewProps } from '../types'

type Draft = number | null

function View({ question, value, onChange, say, scale }: ViewProps<QuestionOf<'slider'>, Draft>) {
  const { min, max, step, low, high, label } = question
  return (
    <Slider
      label={say(label)}
      low={say(low)}
      high={say(high)}
      {...{ min, max, step, value, onChange, scale }}
    />
  )
}

export const slider: QuestionType<QuestionOf<'slider'>, Draft> = {
  empty: null,
  View,
  finish: (value) => (value === null ? { state: 'untouched', value: null } : { state: 'answered', value }),
  reminder: (words) => words.sliderHint,
  describe: (_, value) => String(value),
  scale: ({ min, max, low, high }) => ({
    low,
    high,
    named: false,
    at: (value) => (typeof value === 'number' ? (value - min) / (max - min) : null),
  }),
}
