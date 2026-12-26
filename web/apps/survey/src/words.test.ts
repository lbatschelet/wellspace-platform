import { expect, it } from 'vitest'

import { languageName, wordsFor } from './words'

it('speaks the four languages of the app, and English to everybody else', () => {
  const starts = ['de-CH', 'fr', 'it', 'en-GB', 'pt'].map((language) => wordsFor(language).start)
  expect(new Set(starts.slice(0, 4)).size).toBe(4)
  expect(starts[4]).toBe(starts[3])
})

it('[A3] calls every language by its own name', () => {
  expect(languageName('de')).toBe('Deutsch')
  expect(languageName('not a language')).toBe('not a language')
})
