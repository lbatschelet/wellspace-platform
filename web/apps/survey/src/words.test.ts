import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { expect, it } from 'vitest'

import { SURVEY } from '../../../tests/survey-world'
import { languageName, wordsAlone, wordsOf } from './words'

it('[A3] says what came with the survey, and in its default language what is missing', () => {
  const texts = { ...SURVEY.words, save: { de: 'Los', en: 'Go' }, next: { de: 'Weiter' } }
  const said = wordsOf({ ...SURVEY, words: texts }, 'en')
  expect([said.save, said.next]).toEqual(['Go', 'Weiter'])
})

it('uses every text that the server keeps for it', () => {
  const packages = join(import.meta.dirname, '../../../packages')
  const folders = [import.meta.dirname, join(packages, 'questions/src'), join(packages, 'report/src')]
  const code = folders
    .flatMap((folder) =>
      readdirSync(folder, { encoding: 'utf8', recursive: true }).map((name) => join(folder, name)),
    )
    .filter((name) => /\.tsx?$/.test(name) && !name.includes('.test.'))
    .map((name) => readFileSync(name, 'utf8'))
    .join('\n')
  const unused = Object.keys(SURVEY.words).filter((key) => !new RegExp(`words\\.${key}\\b`).test(code))
  // The server itself says that a survey is closed.
  expect(unused).toEqual(['closed'])
})

it('[U2] says in four languages that there is no survey, and in English to everybody else', () => {
  const says = ['de-CH', 'fr', 'it', 'en-GB', 'pt'].map((language) => wordsAlone(language))
  expect(says.map((words) => words.retry)).toEqual([
    'Noch einmal versuchen',
    'Réessayer',
    'Riprova',
    'Try again',
    'Try again',
  ])
  for (const words of says) expect(Object.values(words).filter(Boolean)).toHaveLength(4)
})

it('[A3] calls every language by its own name', () => {
  expect(languageName('de')).toBe('Deutsch')
  expect(languageName('not a language')).toBe('not a language')
})
