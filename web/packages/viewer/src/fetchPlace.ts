import type { Place } from './types'

export async function fetchPlace(url: string): Promise<Place> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`The place could not be loaded (${response.status})`)
  return (await response.json()) as Place
}
