import type { QuestionOf } from '@wellspace/api'

import { LongestText } from '../editors/LongestText'
import { NumberField } from '../editors/NumberField'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function TextEditor(props: EditorProps<QuestionOf<'text'>>) {
  const { question, onChange } = props
  return (
    <div className="row">
      <NumberField
        label={t('Height in lines')}
        value={question.rows}
        min={1}
        step={1}
        onChange={(rows) => {
          onChange({ ...question, rows })
        }}
      />
      <LongestText {...props} />
    </div>
  )
}
