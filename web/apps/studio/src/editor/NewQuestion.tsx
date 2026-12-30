import type { Question } from '@wellspace/api'
import { Dialog, Field, TextInput } from '@wellspace/design'
import { QUESTION_TYPES, toKey } from '@wellspace/questions/editors'
import { useState } from 'react'

import { t } from '../words'

export interface NewQuestionProps {
  taken: readonly string[]
  language: string
  onAdd: (question: Question) => void
  onClose: () => void
}

/** Asks for the text first, because the question keeps the key made from it, also in the download. */
export function NewQuestion({ taken, language, onAdd, onClose }: NewQuestionProps) {
  const [text, setText] = useState('')
  const label = text.trim()
  return (
    <Dialog title={t('New question')} closeLabel={t('Close')} onClose={onClose}>
      <Field label={t('Question')}>
        <TextInput
          aria-label={t('Question')}
          value={text}
          onChange={({ target }) => {
            setText(target.value)
          }}
        />
      </Field>
      <p>{t('Then choose how it is answered:')}</p>
      <div className="types">
        {(Object.keys(QUESTION_TYPES) as Question['type'][]).map((type) => {
          const { name, about, create } = QUESTION_TYPES[type]
          return (
            <button
              key={type}
              type="button"
              onClick={() => {
                onAdd(create(toKey(label || type, taken), label ? { [language]: label } : {}))
              }}
            >
              <b>{name}</b> <small>{about}</small>
            </button>
          )
        })}
      </div>
    </Dialog>
  )
}
