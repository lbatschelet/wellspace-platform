import type { QuestionOf } from '@wellspace/api'
import { TextArea } from '@wellspace/design'

import { type QuestionType, SKIPPED, type ViewProps } from '../types'

function View({ question, value, onChange, say }: ViewProps<QuestionOf<'text'>, string>) {
  return (
    <TextArea
      aria-label={say(question.label)}
      rows={question.rows}
      maxLength={question.max_length}
      value={value}
      onChange={(event) => {
        onChange(event.target.value)
      }}
    />
  )
}

export const text: QuestionType<QuestionOf<'text'>, string> = {
  begin: () => '',
  View,
  finish: (value) => (value.trim() ? { state: 'answered', value: value.trim() } : SKIPPED),
  describe: (_, value) => String(value),
  reminder: (words) => words.noNames,
}
