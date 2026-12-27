import type { QuestionOf } from '@wellspace/api'
import { Switch } from '@wellspace/design'

import { NumberField } from '../editors/NumberField'
import { OptionsEditor } from '../editors/OptionsEditor'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function RankingEditor({ question, onChange, writing }: EditorProps<QuestionOf<'ranking'>>) {
  return (
    <>
      <p>{t('Putting many things in order is hard, above all on a phone. Offer about six at most.')}</p>
      <OptionsEditor
        options={question.options}
        writing={writing}
        onChange={(options) => {
          onChange({ ...question, options })
        }}
      />
      <NumberField
        label={t('Places to give away')}
        value={question.places}
        min={1}
        step={1}
        onChange={(places) => {
          onChange({ ...question, places })
        }}
      />
      <Switch
        label={t('Show the options in a random order')}
        checked={question.random}
        onChange={(random) => {
          onChange({ ...question, random })
        }}
      />
    </>
  )
}
