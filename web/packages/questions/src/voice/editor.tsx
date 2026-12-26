import type { QuestionOf } from '@wellspace/api'
import { Field, Notice, Select } from '@wellspace/design'

import { LongestText } from '../editors/LongestText'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

const LENGTHS = [30, 60, 120, 180, 300]

export function VoiceEditor(props: EditorProps<QuestionOf<'voice'>>) {
  const { question, onChange } = props
  const label = t('Longest recording')
  return (
    <>
      <Notice>
        {t(
          'Nobody has to speak: writing is always possible instead. Other participants never hear a recording.',
        )}
      </Notice>
      <Notice>{t('A voice can be recognised. Say in the information text who listens to it.')}</Notice>
      <div className="row">
        <Field label={label}>
          <Select
            aria-label={label}
            value={question.max_seconds}
            onChange={(event) => {
              onChange({ ...question, max_seconds: Number(event.target.value) })
            }}
          >
            {LENGTHS.map((seconds) => (
              <option key={seconds} value={seconds}>
                {t('{n} seconds', { n: seconds })}
              </option>
            ))}
          </Select>
        </Field>
        <LongestText {...props} />
      </div>
    </>
  )
}
