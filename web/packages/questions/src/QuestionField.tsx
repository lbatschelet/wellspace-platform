import { Field } from '@wellspace/design'

import { typeOf } from './registry'
import type { ViewProps } from './types'
import type { Question } from '@wellspace/api'

export interface QuestionFieldProps extends ViewProps<Question, unknown> {
  required: boolean
  requiredLabel: string
  error?: string | undefined
}

/** One question as participants see it, whatever its type. */
export function QuestionField({ required, requiredLabel, error, ...view }: QuestionFieldProps) {
  const { question, say, words } = view
  const { View, parts, reminder } = typeOf(question)
  const help = [say(question.help), reminder?.(words, question)].filter(Boolean).join(' ')
  return (
    // Where there are parts, what stands out is the part and not what they have in common.
    <Field
      size={parts ? 'normal' : 'large'}
      label={say(question.label)}
      {...{ required, requiredLabel, error, help }}
    >
      <View {...view} />
    </Field>
  )
}
