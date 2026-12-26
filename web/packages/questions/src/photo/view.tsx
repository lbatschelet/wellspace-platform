import type { QuestionOf } from '@wellspace/api'
import { Notice, PhotoInput } from '@wellspace/design'

import { FileWords } from '../file/FileWords'
import { type FileDraft, fileType, held } from '../file/type'
import { useFile } from '../file/useFile'
import type { ViewProps } from '../types'
import { shrink } from './shrink'
import { PHOTO } from './words'

type State = 'reading' | 'failed'

function View({
  question,
  value,
  onChange,
  say,
  words,
  textOnly,
}: ViewProps<QuestionOf<'photo'>, FileDraft<State>>) {
  const put = useFile(value, onChange)
  const pick = async (file: File) => {
    put('reading')
    try {
      put({ number: crypto.randomUUID(), content: await shrink(file) })
    } catch {
      put('failed')
    }
  }
  return (
    <>
      {!textOnly && (
        <PhotoInput
          takeLabel={words.photoTake}
          chooseLabel={words.photoChoose}
          removeLabel={words.photoRemove}
          alt={words.photo}
          photo={held(value)?.content ?? null}
          onPick={(file) => void pick(file)}
          onRemove={() => {
            put(null)
          }}
        />
      )}
      {value.file === 'reading' && <Notice>{words.photoReading}</Notice>}
      {value.file === 'failed' && <Notice kind="error">{words.photoFailed}</Notice>}
      <FileWords
        label={textOnly ? say(question.label) : words.photoWords}
        placeholder={textOnly ? undefined : words.photoWords}
        maxLength={question.max_length}
        value={value.words}
        onChange={(written) => {
          onChange({ ...value, words: written })
        }}
      />
    </>
  )
}

export const photo = fileType<'photo', State>({
  kind: 'photo',
  name: PHOTO,
  busy: ['reading'],
  unfinished: 'photo_reading',
  View,
  reminder: (words) => words.photoHint,
})
