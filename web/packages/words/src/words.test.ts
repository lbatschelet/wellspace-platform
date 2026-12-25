import { beforeEach, expect, it, vi } from 'vitest'

beforeEach(() => {
  localStorage.clear()
  vi.resetModules()
})

const german = { Save: 'Speichern', '{n} of {total}': '{n} von {total}' }

it.each([
  ['de-CH', 'Speichern'],
  ['en-GB', 'Save'],
  ['fr-CH', 'Save'],
])('speaks the language of the browser: %s', async (browser, expected) => {
  vi.spyOn(navigator, 'language', 'get').mockReturnValue(browser)
  const { translator } = await import('.')
  expect(translator(german)('Save')).toBe(expected)
})

it('remembers a choice', async () => {
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('en-GB')
  const before = await import('.')
  before.setStudioLanguage('de')
  vi.resetModules()
  const after = await import('.')
  expect(after.studioLanguage()).toBe('de')
})

it('fills in values', async () => {
  const { setStudioLanguage, translator } = await import('.')
  setStudioLanguage('de')
  expect(translator(german)('{n} of {total}', { n: 2, total: 7 })).toBe('2 von 7')
})
