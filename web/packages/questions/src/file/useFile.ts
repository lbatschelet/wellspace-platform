import { useEffect, useRef } from 'react'

import type { FileDraft } from './type'

/** Puts the file into the answer. That takes a moment, and people write meanwhile. */
export function useFile<State extends string>(
  value: FileDraft<State>,
  onChange: (value: FileDraft<State>) => void,
) {
  const latest = useRef({ value, onChange })
  useEffect(() => {
    latest.current = { value, onChange }
  })
  return (file: FileDraft<State>['file']) => {
    const next = { ...latest.current.value, file }
    latest.current.value = next
    latest.current.onChange(next)
  }
}
