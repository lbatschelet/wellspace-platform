import {
  type Api,
  ApiError,
  type OthersAnswer,
  type Survey,
  type Text,
  textIn,
  unwrap,
  type Visit,
} from '@wellspace/api'

import type { Address } from './address'
import type { Memory } from './memory'
import { withoutRegion } from './words'

export type Opened =
  | { kind: 'open'; survey: Survey; others: OthersAnswer[] }
  | { kind: 'closed'; title: string; message: string }
  | { kind: 'missing' }

interface Closed {
  title: Text
  message: Text
  default_language: string
}

function over({ title, message, default_language }: Closed, language: string): Opened {
  const say = (text: Text) => textIn(text, language, default_language)
  return { kind: 'closed', title: say(title), message: say(message) }
}

/** Opens the survey. Throws only if trying again could help. */
export async function openSurvey(api: Api, key: string, language: string): Promise<Opened> {
  const params = { params: { path: { key } } }
  try {
    const survey = await unwrap(api.GET('/api/survey/{key}', params))
    // Nice to have: the survey also works without them.
    const others = survey.others_shown
      ? await unwrap(api.GET('/api/survey/{key}/answers', params)).catch(() => [])
      : []
    return { kind: 'open', survey, others }
  } catch (error) {
    if (!(error instanceof ApiError) || error.temporary) throw error
    if (error.status === 410) return over(error.body as Closed, language)
    return { kind: 'missing' }
  }
}

export function needsConsent(survey: Survey): boolean {
  return Object.values(survey.consent).some((text) => text.trim() !== '')
}

export function startLanguage(survey: Survey, remembered: unknown, wanted: readonly string[]): string {
  const candidates = [remembered, ...wanted, ...wanted.map(withoutRegion)]
  return (
    candidates.find((entry): entry is string => survey.languages.includes(entry as string)) ??
    survey.default_language
  )
}

export function speaker(survey: Survey, language: string) {
  return (text: Text) => textIn(text, language, survey.default_language)
}

interface Remembered {
  visit: Visit
  station: string | null
}

export function rememberVisit(memory: Memory, remembered: Remembered): void {
  memory.write('visit', remembered)
}

/** The visit of this browser tab, if it began at this station and saw the version that is current now. */
export function rememberedVisit(memory: Memory, survey: Survey, station: string | null): Visit | null {
  const last = memory.read('visit') as Partial<Remembered> | null
  return last?.visit?.version === survey.version && last.station === station ? last.visit : null
}

export async function startVisit(
  api: Api,
  address: Address,
  options: { language: string; consent: boolean },
): Promise<Visit> {
  const path = { key: address.survey }
  const body = { ...options, station: address.station }
  return unwrap(api.POST('/api/survey/{key}/visits', { params: { path }, body }))
}
