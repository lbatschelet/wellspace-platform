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
  const { View } = typeOf(question)
  const help = [say(question.help), question.type === 'text' ? words.noNames : ''].filter(Boolean).join(' ')
  return (
    <Field size="large" label={say(question.label)} {...{ required, requiredLabel, error, help }}>
      <View {...view} />
    </Field>
  )
}
