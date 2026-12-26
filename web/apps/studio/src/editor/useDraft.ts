import { ApiError, type StudioSurvey, type SurveyDocument, unwrap } from '@wellspace/api'
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useState } from 'react'
import { useBlocker } from 'react-router'

import { api, read } from '../data'
import { messageOf } from '../ui/useAction'

const SURVEY = '/api/studio/projects/{project}/surveys/{survey}'

/** The survey as it is being written. Changes stay in the browser until they are saved. */
export function useDraft(project: string, saved: StudioSurvey) {
  const queries = useQueryClient()
  // What the changes build on. Kept apart from `saved`, which can move on when someone else saves:
  // the server then refuses this draft instead of overwriting the other person's work.
  const [{ survey, document }, setState] = useState({ survey: saved, document: saved.document })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [conflict, setConflict] = useState(false)
  const changed = document !== survey.document
  const params = { path: { project, survey: saved.id } }

  useEffect(() => {
    if (!changed) return
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    return () => {
      window.removeEventListener('beforeunload', warn)
    }
  }, [changed])
  const blocker = useBlocker(
    useCallback(
      ({ currentLocation, nextLocation }) => changed && currentLocation.pathname !== nextLocation.pathname,
      [changed],
    ),
  )

  /** Builds on `latest` from now on. Keeps what somebody has written since `document` was sent. */
  const adopt = (latest: StudioSurvey) => {
    setState((now) => {
      const written = now.document !== document && now.document !== now.survey.document
      return { survey: latest, document: written ? now.document : latest.document }
    })
  }
  if (!changed && saved.revision > survey.revision) adopt(saved)

  const take = (latest: StudioSurvey) => {
    queries.setQueryData(read.survey(project, saved.id).queryKey, latest)
    adopt(latest)
    return latest
  }
  const attempt = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      await queries.invalidateQueries({ queryKey: ['project', project, 'surveys'] })
    } catch (caught) {
      setConflict(caught instanceof ApiError && caught.status === 409)
      setError(messageOf(caught))
    } finally {
      setBusy(false)
    }
  }
  const save = async () => {
    if (!changed) return survey
    const body = { revision: survey.revision, document }
    return take(await unwrap(api.PUT(`${SURVEY}/draft`, { params, body })))
  }

  return {
    survey,
    document,
    change: (next: SurveyDocument) => {
      setState((now) => ({ ...now, document: next }))
    },
    changed,
    busy,
    error,
    conflict,
    blocker,
    save: () => attempt(save),
    publish: () =>
      attempt(async () => {
        const { revision } = await save()
        take(await unwrap(api.POST(`${SURVEY}/publish`, { params, body: { revision } })))
      }),
    setOpen: (open: boolean) =>
      attempt(async () => {
        await save()
        take(await unwrap(api.PUT(`${SURVEY}/open`, { params, body: { open } })))
      }),
    /** Gives up the own changes and takes what someone else saved. */
    reload: () =>
      attempt(async () => {
        take(await unwrap(api.GET(SURVEY, { params })))
        setConflict(false)
      }),
  }
}

export type Draft = ReturnType<typeof useDraft>
