import type { QuestionOf } from '@wellspace/api'
import { Notice } from '@wellspace/design'

import { LongestText } from '../editors/LongestText'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

export function PhotoEditor(props: EditorProps<QuestionOf<'photo'>>) {
  return (
    <>
      <Notice>
        {t(
          'Nobody has to send a photo: writing is always possible instead. Other participants never see it.',
        )}
      </Notice>
      <LongestText {...props} />
    </>
  )
}
