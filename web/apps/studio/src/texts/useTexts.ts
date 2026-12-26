import { ApiError } from '@wellspace/api'
import { useState } from 'react'

import { messageOf } from '../ui/useAction'
import { type Change, type Changes, withoutSent } from './entries'

export interface Source {
  save: (changes: Change[]) => Promise<unknown>
  /** Reads the texts again. */
  refresh: () => Promise<unknown>
}

/** Changes stay in the browser until they are saved, and longer if that does not work. */
export function useTexts({ save, refresh }: Source) {
  const [changes, setChanges] = useState<Changes>({})
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<unknown>(null)
  return {
    changes,
    setChanges,
    changed: Object.keys(changes).length > 0,
    busy,
    error: failure === null ? null : messageOf(failure),
    conflict: failure instanceof ApiError && failure.status === 409,
    save: async () => {
      setBusy(true)
      setFailure(null)
      try {
        await save(Object.values(changes))
        await refresh()
        setChanges((now) => withoutSent(now, changes))
      } catch (caught) {
        setFailure(caught)
      } finally {
        setBusy(false)
      }
    },
    /** Gives up the own changes and takes what someone else saved. */
    reload: async () => {
      await refresh()
      setChanges({})
      setFailure(null)
    },
  }
}
