import { SearchInput } from '@wellspace/design'
import { useEffect, useRef, useState } from 'react'

import { t } from '../words'

const PAUSE_MS = 300

/** Searches as soon as the person stops typing. */
export function AnswerSearch({ onSearch }: { onSearch: (words: string) => void }) {
  const [text, setText] = useState('')
  const waiting = useRef<number>(undefined)
  useEffect(
    () => () => {
      window.clearTimeout(waiting.current)
    },
    [],
  )
  return (
    <SearchInput
      aria-label={t('Search in the answers')}
      placeholder={t('Search in the answers')}
      maxLength={200}
      value={text}
      onChange={({ target }) => {
        setText(target.value)
        window.clearTimeout(waiting.current)
        waiting.current = window.setTimeout(() => {
          onSearch(target.value.trim())
        }, PAUSE_MS)
      }}
    />
  )
}
