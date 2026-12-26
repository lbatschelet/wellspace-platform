import type { QuestionOf } from '@wellspace/api'

import { LocalText } from '../editors/LocalText'
import { OptionsEditor } from '../editors/OptionsEditor'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function InfluenceEditor({ question, onChange, writing }: EditorProps<QuestionOf<'influence'>>) {
  return (
    <>
      <OptionsEditor
        options={question.options}
        writing={writing}
        onChange={(options) => {
          onChange({ ...question, options })
        }}
      />
      <div className="row">
        <LocalText
          label={t('Left end (−1)')}
          text={question.low}
          writing={writing}
          onChange={(low) => {
            onChange({ ...question, low })
          }}
        />
        <LocalText
          label={t('Right end (+1)')}
          text={question.high}
          writing={writing}
          onChange={(high) => {
            onChange({ ...question, high })
          }}
        />
      </div>
    </>
  )
}
