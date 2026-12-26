import type { QuestionOf } from '@wellspace/api'
import { Notice, PhotoInput, TextArea } from '@wellspace/design'
import { useEffect, useRef } from 'react'

import { type QuestionType, SKIPPED, type ViewProps } from '../types'
import { shrink } from './shrink'

interface Photo {
  number: string
  content: Blob
}

interface Draft {
  photo: Photo | 'reading' | 'failed' | null
  words: string
}

interface Answer {
  photo: string | null
  words: string | null
  lost: boolean
}

const PHOTO = { de: 'Foto', en: 'Photo', fr: 'Photo', it: 'Foto' }

const taken = ({ photo }: Draft): Photo | null => (typeof photo === 'string' ? null : photo)

function answer(draft: Draft): Answer {
  return { photo: taken(draft)?.number ?? null, words: draft.words.trim() || null, lost: false }
}

function View({ question, value, onChange, say, words, textOnly }: ViewProps<QuestionOf<'photo'>, Draft>) {
  // Preparing a photo takes a moment, and people write meanwhile.
  const latest = useRef(value)
  useEffect(() => {
    latest.current = value
  })
  const put = (photo: Draft['photo']) => {
    latest.current = { ...latest.current, photo }
    onChange(latest.current)
  }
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
          photo={taken(value)?.content ?? null}
          onPick={(file) => void pick(file)}
          onRemove={() => {
            put(null)
          }}
        />
      )}
      {value.photo === 'reading' && <Notice>{words.photoReading}</Notice>}
      {value.photo === 'failed' && <Notice kind="error">{words.photoFailed}</Notice>}
      <TextArea
        aria-label={textOnly ? say(question.label) : words.photoWords}
        placeholder={textOnly ? undefined : words.photoWords}
        maxLength={question.max_length}
        value={value.words}
        onChange={(event) => {
          onChange({ ...value, words: event.target.value })
        }}
      />
    </>
  )
}

export const photo: QuestionType<QuestionOf<'photo'>, Draft> = {
  empty: { photo: null, words: '' },
  View,
  finish(draft) {
    if (draft.photo === 'reading') return 'photo_reading'
    const value = answer(draft)
    return value.photo || value.words ? { state: 'answered', value } : SKIPPED
  },
  files(draft) {
    const photo = taken(draft)
    return photo ? [{ ...photo, without: { ...answer(draft), photo: null, lost: true } }] : []
  },
  describe(_, value, say) {
    const { photo, words } = value as Answer
    return [photo && say(PHOTO), words].filter(Boolean).join(': ')
  },
  reminder: (words) => words.photoHint,
}
