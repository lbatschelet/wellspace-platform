import type { QuestionOf } from '@wellspace/api'
import { Switch } from '@wellspace/design'

import { LocalText } from '../editors/LocalText'
import { OptionsEditor } from '../editors/OptionsEditor'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function ChoiceEditor({ question, onChange, writing }: EditorProps<QuestionOf<'choice'>>) {
  const { options, multiple, other } = question
  return (
    <>
      <OptionsEditor
        options={options}
        writing={writing}
        onChange={(changed) => {
          onChange({ ...question, options: changed })
        }}
      />
      <Switch
        label={t('Allow several answers')}
        checked={multiple}
        onChange={(on) => {
          onChange({ ...question, multiple: on })
        }}
      />
      <Switch
        label={t('Offer “Other” with a text field')}
        checked={other !== null}
        onChange={(on) => {
          onChange({ ...question, other: on ? { label: {}, max_length: 500 } : null })
        }}
      />
      {other && (
        <LocalText
          label={t('Label of “Other”')}
          text={other.label}
          writing={writing}
          onChange={(label) => {
            onChange({ ...question, other: { ...other, label } })
          }}
        />
      )}
    </>
  )
}
