import type { QuestionOf } from '@wellspace/api'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, expect, it, vi } from 'vitest'

import { noMap, WORDS } from '../../../tests/question-words'
import { describe, QuestionField, typeOf } from '.'

const picture = (key: string, name: string, retired = false) => ({
  ...{ key, label: { de: name }, retired, picture: `number-of-${key}` },
})
const question: QuestionOf<'pictures'> = {
  ...{ key: 'view', type: 'pictures', label: { de: 'Wo wärst du lieber?' }, help: {} },
  ...{ about_person: false, retired: false, random: false, captions: false },
  options: [picture('avenue', 'Allee'), picture('old', 'Früher', true), picture('square', 'Platz')],
}
const say = (texts: Record<string, string>) => texts.de ?? ''

afterEach(() => {
  vi.restoreAllMocks()
})

/** Shows the pictures and returns what would be sent at this moment. */
function show(changes: Partial<QuestionOf<'pictures'>> = {}) {
  const asked = { ...question, ...changes }
  let current = typeOf(asked).begin(asked)
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    const view = { question: asked, value, say, words: WORDS, pointAt: noMap }
    return <QuestionField {...view} onChange={setValue} required={false} requiredLabel="nötig" />
  }
  render(<Example />)
  return () => typeOf(asked).finish(current, asked)
}

const shown = () => screen.getAllByRole('radio').map((radio) => radio.closest('label')?.querySelector('img'))
const choose = (name: string) => userEvent.click(screen.getByRole('radio', { name }))

it('[W1] lets one choose a picture, and change to another', async () => {
  const sent = show()
  expect(shown().map((image) => image?.getAttribute('src'))).toEqual([
    '/pictures/number-of-avenue',
    '/pictures/number-of-square',
  ])
  expect(sent()).toEqual({ state: 'skipped', value: null })
  await choose('Allee')
  await choose('Platz')
  expect(screen.getByRole('radio', { name: 'Platz' })).toBeChecked()
  expect(screen.getByRole('radio', { name: 'Allee' })).not.toBeChecked()
  expect(sent()).toEqual({ state: 'answered', value: { option: 'square', order: null } })
})

it('[W1] writes what the pictures show only if the question says so', () => {
  show()
  expect(screen.queryByText('Allee')).toBeNull()
  show({ captions: true })
  expect(screen.getByText('Allee')).toBeVisible()
})

it('[W1] sends the random order in which the pictures were shown', async () => {
  vi.spyOn(Math, 'random').mockReturnValue(0.99)
  const sent = show({ random: true })
  expect(shown().map((image) => image?.alt)).toEqual(['Platz', 'Allee'])
  await choose('Allee')
  expect(sent()).toMatchObject({ value: { option: 'avenue', order: ['square', 'avenue'] } })
})

it('[W2] describes the chosen picture by what it shows, also one no longer offered', () => {
  expect(describe(question, { option: 'old', order: null }, say, WORDS)).toBe('Früher')
})
