import type { QuestionOf } from '@wellspace/api'
import { Switch } from '@wellspace/design'

import { LocalText } from '../editors/LocalText'
import { OptionsEditor } from '../editors/OptionsEditor'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function StepsEditor({ question, onChange, writing }: EditorProps<QuestionOf<'steps'>>) {
  const { options, unsure } = question
  return (
    <>
      <p>
        {t('Name every step, in order from one end to the other. Five to seven steps usually work best.')}
      </p>
      <OptionsEditor
        options={options}
        writing={writing}
        onChange={(changed) => {
          onChange({ ...question, options: changed })
        }}
      />
      <Switch
        label={t('Offer “Don’t know” below the scale')}
        checked={unsure !== null}
        onChange={(on) => {
          onChange({ ...question, unsure: on ? {} : null })
        }}
      />
      {unsure && (
        <LocalText
          label={t('Label of “Don’t know”')}
          text={unsure}
          writing={writing}
          onChange={(label) => {
            onChange({ ...question, unsure: label })
          }}
        />
      )}
    </>
  )
}
