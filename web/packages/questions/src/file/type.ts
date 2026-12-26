import type { QuestionOf, Text } from '@wellspace/api'

import { type QuestionType, SKIPPED, type Unfinished } from '../types'

type Kind = 'photo' | 'voice'

/** A file on the phone, with the number it will have on the server. */
interface Held {
  number: string
  content: Blob
}

/** `State` says why there is no file yet, in the words of its type. */
export interface FileDraft<State extends string> {
  file: Held | State | null
  words: string
}

type Answer = Record<string, unknown> & { words: string | null }

export function held({ file }: FileDraft<string>): Held | null {
  return typeof file === 'string' ? null : file
}

interface About<K extends Kind, State extends string> extends Pick<
  QuestionType<QuestionOf<K>, FileDraft<State>>,
  'View' | 'reminder'
> {
  kind: K
  /** Stands for the file wherever an answer is told in words. */
  name: Text
  /** While one of these lasts, the answer cannot be sent. */
  busy: readonly State[]
  unfinished: Unfinished
}

/** What all questions have in common that take a file, words, or both. */
export function fileType<K extends Kind, State extends string>(
  about: About<K, State>,
): QuestionType<QuestionOf<K>, FileDraft<State>> {
  const { kind, name, busy, unfinished, ...rest } = about
  const answer = (draft: FileDraft<State>): Answer => ({
    [kind]: held(draft)?.number ?? null,
    words: draft.words.trim() || null,
    lost: false,
  })
  return {
    ...rest,
    empty: { file: null, words: '' },
    finish(draft) {
      if (busy.some((state) => state === draft.file)) return unfinished
      const value = answer(draft)
      return value[kind] || value.words ? { state: 'answered', value } : SKIPPED
    },
    files(draft) {
      const file = held(draft)
      return file ? [{ ...file, without: { ...answer(draft), [kind]: null, lost: true } }] : []
    },
    describe(_, value, say) {
      const given = value as Answer
      return [given[kind] && say(name), given.words].filter(Boolean).join(': ')
    },
  }
}
