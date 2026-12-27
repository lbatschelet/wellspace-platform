import type { QuestionOf } from '@wellspace/api'
import { Switch } from '@wellspace/design'

import { OptionsEditor } from '../editors/OptionsEditor'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'
import { ScaleEditor } from '../scale/ScaleEditor'

export function BlockEditor(props: EditorProps<QuestionOf<'block'>>) {
  const { question, onChange, writing } = props
  return (
    <>
      <OptionsEditor
        options={question.statements}
        writing={writing}
        words={{
          title: t('Statements'),
          about: t('Each one is shown on a screen of its own, with the scale below it.'),
          one: (n, language) => t('Statement {n} ({language})', { n, language }),
          another: t('New statement'),
        }}
        onChange={(statements) => {
          onChange({ ...question, statements })
        }}
      />
      <Switch
        label={t('Show the statements in a random order')}
        checked={question.random}
        onChange={(random) => {
          onChange({ ...question, random })
        }}
      />
      <ScaleEditor {...props} />
    </>
  )
}
