import { unwrap } from '@wellspace/api'
import { useEffect, useState, useSyncExternalStore } from 'react'

import type { AppProps, Services } from './services'
import { Outbox, type Post } from './outbox'

const FILE_URL = '/api/survey/{key}/visits/{visit}/questions/{question}/files/{number}'

/** The answers of this device. Sends what is left over from last time, and again when the internet returns. */
export function useOutbox({ api, device, files }: Services, key: string, onReady: AppProps['onReady']) {
  const [outbox] = useState(() => {
    const url = '/api/survey/{key}/submissions/{submission}'
    const post = {
      send: (submission, body) => unwrap(api.PUT(url, { params: { path: { key, submission } }, body })),
      sendFile: (visit, { question, number, content }) =>
        unwrap(
          api.POST(FILE_URL, {
            params: { path: { key, visit, question, number } },
            // The generated types describe a file as text.
            body: { file: content as unknown as string },
            bodySerializer: () => {
              const form = new FormData()
              form.set('file', content)
              return form
            },
          }),
        ),
      withdraw: (submission, visit) =>
        unwrap(api.DELETE(url, { params: { path: { key, submission }, query: { visit } } })),
    } satisfies Post
    return new Outbox(device, post, files)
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
