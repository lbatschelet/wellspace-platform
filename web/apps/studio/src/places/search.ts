import type { Corner } from './tiles'
import { t } from '../words'

export interface Found {
  id: number
  name: string
  corner: Corner
}

const ADDRESS = 'https://api3.geo.admin.ch/rest/services/ech/SearchServer'

/** Looks up a place name or an address in the official directory of swisstopo. */
export async function search(text: string): Promise<Found[]> {
  const question = new URLSearchParams({ searchText: text, type: 'locations', sr: '2056', limit: '6' })
  const reply = await fetch(`${ADDRESS}?${question}`)
  if (!reply.ok) throw new Error(t('The search does not answer. Move the map by hand.'))
  return readResults(await reply.json())
}

interface Reply {
  results?: { id: number; attrs?: { label?: string; x?: number; y?: number } }[]
}

export function readResults(reply: unknown): Found[] {
  return ((reply as Reply).results ?? []).flatMap(({ id, attrs }) => {
    if (!attrs?.label || !attrs.x || !attrs.y) return []
    // In the Swiss grid east is always the larger number, whichever way the axes are named.
    const corner: Corner = [Math.max(attrs.x, attrs.y), Math.min(attrs.x, attrs.y)]
    return [{ id, name: attrs.label.replaceAll(/<[^>]*>/g, ''), corner }]
  })
}
