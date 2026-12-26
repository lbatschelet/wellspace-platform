export interface Address {
  survey: string
  station: string | null
  /** A shared tablet: remembers nothing and starts over when nobody uses it. */
  kiosk: boolean
}

/** Reads `/s/<survey>`, `/s/<survey>/<station>` and the same with `/kiosk`. */
export function readAddress(path: string): Address | null {
  let parts: string[]
  try {
    parts = path.split('/').filter(Boolean).map(decodeURIComponent)
  } catch {
    return null
  }
  const [kind, survey, station] = parts
  if ((kind !== 's' && kind !== 'kiosk') || !survey) return null
  return { survey, station: station ?? null, kiosk: kind === 'kiosk' }
}
