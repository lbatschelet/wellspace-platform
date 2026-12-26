import { type Api, unwrap } from '@wellspace/api'
import { useEffect, useState, useSyncExternalStore } from 'react'

import type { AppProps } from './services'
import type { Memory } from './memory'
import { Outbox } from './outbox'

/** The answers of this device. Sends what is left over from last time, and again when the internet returns. */
export function useOutbox(api: Api, key: string, memory: Memory, onReady: AppProps['onReady']) {
  const [outbox] = useState(() => {
    const url = '/api/survey/{key}/submissions/{submission}'
    return new Outbox(memory, {
      send: (submission, body) => unwrap(api.PUT(url, { params: { path: { key, submission } }, body })),
      withdraw: (submission, visit) =>
        unwrap(api.DELETE(url, { params: { path: { key, submission }, query: { visit } } })),
    })
  })
  const sent = useSyncExternalStore(outbox.subscribe, outbox.list)
  useEffect(() => {
    const flush = () => void outbox.flush()
    flush()
    window.addEventListener('online', flush)
    return () => {
      window.removeEventListener('online', flush)
    }
  }, [outbox])
  useEffect(() => onReady?.(outbox), [outbox, onReady])
  return { outbox, sent }
}
