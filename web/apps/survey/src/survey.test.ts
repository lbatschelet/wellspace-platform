import { createApi, type Survey } from '@wellspace/api'
import { expect, it, vi } from 'vitest'

import { openSurvey, speaker, startLanguage } from './survey'

it("[A3] falls back to the survey's default language, not to the browser's", () => {
  const say = speaker({ default_language: 'en' } as Survey, 'fr')
  expect(say({ de: 'Hallo', en: 'Hello' })).toBe('Hello')
  expect(say({ de: 'Hallo', en: 'Hello', fr: 'Salut' })).toBe('Salut')
})

it('[A3] names a closed survey in its default language if there is no translation', async () => {
  const body = { problems: [], title: { de: 'Hitze', en: 'Heat' }, default_language: 'en' }
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(body), { status: 410 })))
  const open = (language: string) => openSurvey(createApi('http://test'), 'heat', language)
  await expect(open('fr')).resolves.toEqual({ kind: 'closed', title: 'Heat' })
  await expect(open('de')).resolves.toEqual({ kind: 'closed', title: 'Hitze' })
})

it("[A3] begins in a language of the person, or else in the survey's own", () => {
  const survey = { languages: ['de', 'fr'], default_language: 'de' } as Survey
  expect(startLanguage(survey, 'fr', ['de'])).toBe('fr')
  expect(startLanguage(survey, null, ['en', 'fr-CH'])).toBe('fr')
  expect(startLanguage(survey, 'xx', ['en'])).toBe('de')
})
