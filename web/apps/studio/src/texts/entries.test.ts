import type { AppText } from '@wellspace/api'
import { expect, it } from 'vitest'

import { gaps, isMissing, withChange, withoutSent, written } from './entries'

const save: AppText = { key: 'save', usual: { de: 'Absenden', en: 'Send' }, own: { de: 'Los' } }
const step: AppText = { key: 'step', usual: { en: '{n} of {total}' }, own: {} }

it('shows what was just written, or else what is saved', () => {
  const changes = withChange({}, save, 'de', 'Ab')
  expect([written(save, 'de', changes), written(save, 'de', {}), written(save, 'fr', changes)]).toEqual([
    'Ab',
    'Los',
    '',
  ])
})

it('remembers what stood there first, and forgets a change that is taken back', () => {
  const once = withChange({}, save, 'de', 'A')
  const meanwhile = { ...save, own: { de: 'Theirs' } }
  const twice = withChange(once, meanwhile, 'de', 'Ab')
  expect(twice).toEqual({ 'save.de': { key: 'save', language: 'de', before: 'Los', text: 'Ab' } })
  expect(withChange(twice, meanwhile, 'de', 'Los')).toEqual({})
  expect(withChange(once, step, 'fr', 'x')).toMatchObject({ 'step.fr': { before: '' }, 'save.de': {} })
})

it('[V1] keeps what was written while something was being saved', () => {
  const sent = withChange(withChange({}, save, 'de', 'Ab '), save, 'en', 'Go')
  const later = withChange(withChange(sent, save, 'de', 'Ab damit'), step, 'fr', 'x')
  expect(withoutSent(later, sent)).toEqual({
    'save.de': { key: 'save', language: 'de', before: 'Ab', text: 'Ab damit' },
    'step.fr': { key: 'step', language: 'fr', before: '', text: 'x' },
  })
})

it('[V9] knows what is missing, and which gaps have to stay', () => {
  const own = { ...save, own: { rm: 'Trametter' } }
  expect(['de', 'rm', 'sq'].map((language) => isMissing(own, language))).toEqual([false, false, true])
  expect(isMissing(save, 'de')).toBe(false)
  expect([gaps(step), gaps(save), gaps({ ...step, usual: {} })]).toEqual(['{n} {total}', '', ''])
})
