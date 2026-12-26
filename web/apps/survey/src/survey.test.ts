import { createApi, type Survey } from '@wellspace/api'
import { expect, it, vi } from 'vitest'

import { serve } from '../../../tests/server'
import { lasting } from './memory'
import { needsConsent, openSurvey, rememberedVisit, speaker, startLanguage, startVisit } from './survey'

it("[A3] falls back to the survey's default language, not to the browser's", () => {
  const say = speaker({ default_language: 'en' } as Survey, 'fr')
  expect(say({ de: 'Hallo', en: 'Hello' })).toBe('Hello')
  expect(say({ de: 'Hallo', en: 'Hello', fr: 'Salut' })).toBe('Salut')
})

it('[A3] names a closed survey in its default language if there is no translation', async () => {
  const texts = { title: { de: 'Hitze', en: 'Heat' }, message: { de: 'Vorbei', en: 'Over' } }
  const body = { problems: [], ...texts, default_language: 'en' }
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(body), { status: 410 })))
  const open = (language: string) => openSurvey(createApi('http://test'), 'heat', language)
  await expect(open('fr')).resolves.toEqual({ kind: 'closed', title: 'Heat', message: 'Over' })
  await expect(open('de')).resolves.toEqual({ kind: 'closed', title: 'Hitze', message: 'Vorbei' })
})

it("[A3] begins in a language of the person, or else in the survey's own", () => {
  const survey = { languages: ['de', 'fr'], default_language: 'de' } as Survey
  expect(startLanguage(survey, 'fr', ['de'])).toBe('fr')
  expect(startLanguage(survey, null, ['en', 'fr-CH'])).toBe('fr')
  expect(startLanguage(survey, 'xx', ['en'])).toBe('de')
})

it('asks for consent only if there is a text to agree to', () => {
  expect(needsConsent({ consent: {} } as Survey)).toBe(false)
  expect(needsConsent({ consent: { de: ' ', fr: '' } } as unknown as Survey)).toBe(false)
  expect(needsConsent({ consent: { de: '', fr: 'Oui' } } as unknown as Survey)).toBe(true)
})

it('takes up no visit that is damaged, of another version or of another station', () => {
  const memory = lasting('test:', localStorage)
  const survey = { version: 2 } as Survey
  const visit = { id: 'v', version: 2 }
  const found = (written: unknown) => {
    memory.write('visit', written)
    return rememberedVisit(memory, survey, 'a')
  }
  expect(found({ visit, station: 'a' })).toEqual(visit)
  for (const other of [
    null,
    { station: 'a' },
    { visit, station: 'b' },
    { visit: { ...visit, version: 1 }, station: 'a' },
  ])
    expect(found(other)).toBeNull()
})

it('begins a visit of this survey, at this station', async () => {
  const asked = serve({ 'POST /api/survey/heat/visits': () => ({ id: 'v' }) })
  const options = { language: 'de', consent: true }
  await expect(
    startVisit(createApi('http://test'), { survey: 'heat', station: 'a' } as never, options),
  ).resolves.toEqual({ id: 'v' })
  expect(asked[0]?.body).toEqual({ ...options, station: 'a' })
})
