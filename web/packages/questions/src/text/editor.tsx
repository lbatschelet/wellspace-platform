import type { QuestionOf } from '@wellspace/api'

import { NumberField } from '../editors/NumberField'
import type { EditorProps } from '../editors/types'

export function TextEditor({ question, onChange }: EditorProps<QuestionOf<'text'>>) {
  return (
    <div className="row">
      <NumberField
        label="Height in lines"
        value={question.rows}
        min={1}
        step={1}
        onChange={(rows) => {
          onChange({ ...question, rows })
        }}
      />
      <NumberField
        label="Longest text, in characters"
        value={question.max_length}
        min={1}
        step={1}
        onChange={(max_length) => {
          onChange({ ...question, max_length })
        }}
      />
    </div>
  )
}
