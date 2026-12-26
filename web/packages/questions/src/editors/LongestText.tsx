import type { Question } from '@wellspace/api'

import { NumberField } from './NumberField'
import type { EditorProps } from './types'
import { t } from './words'

type Writable = Extract<Question, { max_length: number }>

/** For every type in which participants write. */
export function LongestText<Q extends Writable>({ question, onChange }: EditorProps<Q>) {
  return (
    <NumberField
      label={t('Longest text, in characters')}
      value={question.max_length}
      min={1}
      step={1}
      onChange={(max_length) => {
        onChange({ ...question, max_length })
      }}
    />
  )
}
