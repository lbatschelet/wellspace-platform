import type { QuestionOf } from '@wellspace/api'
import { ChoiceList, RatedChoice } from '@wellspace/design'
import { useId } from 'react'

import { labelOf } from '../labelOf'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

/** Null: ticked, but the slider was not moved yet. */
type Draft = Record<string, number | null>

function View({ question, value, onChange, say }: ViewProps<QuestionOf<'influence'>, Draft>) {
  const name = useId()
  return (
    <ChoiceList>
      {question.options
        .filter((option) => !option.retired)
        .map(({ key, label }) => (
          <RatedChoice
            key={key}
            name={name}
            label={say(label)}
            low={say(question.low)}
            high={say(question.high)}
            min={-1}
            max={1}
            step={0.05}
            checked={key in value}
            value={value[key] ?? null}
            onCheck={(on) => {
              const rest = Object.fromEntries(Object.entries(value).filter(([other]) => other !== key))
              onChange(on ? { ...rest, [key]: null } : rest)
            }}
            onChange={(rating) => {
              onChange({ ...value, [key]: rating })
            }}
          />
        ))}
    </ChoiceList>
  )
}

function signed(value: number): string {
  return value > 0 ? `+${value}` : String(value)
}

export const influence: QuestionType<QuestionOf<'influence'>, Draft> = {
  begin: () => ({}),
  View,
  finish(value) {
    const ratings = Object.entries(value)
    if (ratings.length === 0) return SKIPPED
    // Ticking says “this matters”; a slider left in the middle then means neither good nor bad.
    return {
      state: 'answered',
      value: Object.fromEntries(ratings.map(([key, rating]) => [key, rating ?? 0])),
    }
  },
  describe(question, value, say) {
    return Object.entries(value as Record<string, number>)
      .map(([key, rating]) => `${labelOf(question.options, key, say)} ${signed(rating)}`)
      .join(', ')
  },
}
