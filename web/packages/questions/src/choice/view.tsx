import type { QuestionOf } from '@wellspace/api'
import { Choice, ChoiceList, TextInput } from '@wellspace/design'
import { useId } from 'react'

import { labelOf } from '../labelOf'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

interface Draft {
  options: string[]
  /** Null while “Other” is not chosen. */
  other: string | null
}

const EMPTY: Draft = { options: [], other: null }

function View({ question, value, onChange, say, words }: ViewProps<QuestionOf<'choice'>, Draft>) {
  const name = useId()
  const { multiple, options, other } = question
  const start = multiple ? value : EMPTY
  const tick = (key: string, on: boolean) => {
    const rest = start.options.filter((chosen) => chosen !== key)
    onChange({ ...start, options: on ? [...rest, key] : rest })
  }
  const shared = { kind: multiple ? 'many' : 'one', name } as const
  return (
    <>
      <ChoiceList>
        {options
          .filter((option) => !option.retired)
          .map(({ key, label }) => (
            <Choice
              key={key}
              {...shared}
              checked={value.options.includes(key)}
              onChange={(on) => {
                tick(key, on)
              }}
            >
              {say(label)}
            </Choice>
          ))}
        {other && (
          <Choice
            {...shared}
            checked={value.other !== null}
            onChange={(on) => {
              onChange({ ...start, other: on ? '' : null })
            }}
          >
            {say(other.label)}
          </Choice>
        )}
      </ChoiceList>
      {other && value.other !== null && (
        <TextInput
          aria-label={words.otherText}
          placeholder={words.otherText}
          maxLength={other.max_length}
          value={value.other}
          onChange={(event) => {
            onChange({ ...value, other: event.target.value })
          }}
        />
      )}
    </>
  )
}

export const choice: QuestionType<QuestionOf<'choice'>, Draft> = {
  begin: () => EMPTY,
  View,
  finish(value) {
    if (value.other?.trim() === '') return 'other_missing'
    if (value.options.length === 0 && value.other === null) return SKIPPED
    return { state: 'answered', value: { options: value.options, other: value.other } }
  },
  describe(question, value, say) {
    const { options, other } = value as Draft
    const chosen = options.map((key) => labelOf(question.options, key, say))
    return [...chosen, ...(other === null ? [] : [other])].join(', ')
  },
}
