import type { NewReport } from '@wellspace/api'
import { useEffect, useState } from 'react'

export type Details = NewReport['details']

/** The version this server runs. It says so only where it was set up for real. */
async function versionOf(address: string): Promise<string> {
  const reply = await fetch(address)
  const [version = ''] = /^[0-9a-f]{7}/.exec(await reply.text()) ?? []
  return version
}

/** What goes with a report, so that a problem can be found. */
export function useDetails(page: string, language: string): Details {
  const [version, setVersion] = useState('')
  useEffect(() => {
    // Without it the report is still worth sending.
    versionOf(new URL('/version', location.href).href).then(setVersion, () => undefined)
  }, [])
  return {
    page,
    browser: navigator.userAgent.slice(0, 500),
    screen: `${window.innerWidth} × ${window.innerHeight}`,
    language,
    version,
  }
}
