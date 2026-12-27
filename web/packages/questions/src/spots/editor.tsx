import type { QuestionOf } from '@wellspace/api'
import { Switch } from '@wellspace/design'

import { LongestText } from '../editors/LongestText'
import { NumberField } from '../editors/NumberField'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function SpotsEditor(props: EditorProps<QuestionOf<'spots'>>) {
  const { question, onChange } = props
  return (
    <>
      <p>
        {t(
          'Ask for one clear thing, such as the hottest spot. The reason tells you more than the spot alone.',
        )}
      </p>
      <NumberField
        label={t('Spots at most')}
        value={question.most}
        min={1}
        step={1}
        onChange={(most) => {
          onChange({ ...question, most })
        }}
      />
      <Switch
        label={t('Ask why, for every spot')}
        checked={question.reasons}
        onChange={(reasons) => {
          onChange({ ...question, reasons })
        }}
      />
      {question.reasons && <LongestText {...props} />}
    </>
  )
}
