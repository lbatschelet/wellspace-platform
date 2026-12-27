import type { QuestionOf } from '@wellspace/api'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, expect, it, vi } from 'vitest'

import { noMap, WORDS } from '../../../tests/question-words'
import { describe, QuestionField, typeOf } from '.'

const option = (key: string, name: string, retired = false) => ({ key, label: { de: name }, retired })
const question: QuestionOf<'ranking'> = {
  ...{ key: 'help', type: 'ranking', label: { de: 'Was hilft?' }, help: {} },
  ...{ about_person: false, retired: false, random: false, places: 2 },
  options: [
    option('trees', 'Bäume'),
    option('water', 'Wasser'),
    option('old', 'Früher', true),
    option('roof', 'Dach'),
  ],
}
const say = (texts: Record<string, string>) => texts.de ?? ''

afterEach(() => {
  vi.restoreAllMocks()
})

/** Shows a ranking and returns what would be sent at this moment. */
function show(asked: QuestionOf<'ranking'>) {
  let current = typeOf(asked).begin(asked)
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question: asked, value, say }}
        onChange={setValue}
        words={WORDS}
        pointAt={noMap}
        required={false}
        requiredLabel="nötig"
      />
    )
  }
  render(<Example />)
  return () => typeOf(asked).finish(current, asked)
}

const names = () => screen.getAllByRole('button').map((button) => button.textContent.trim())
const tap = (name: RegExp) => userEvent.click(screen.getByRole('button', { name }))

it('[W1] gives away the places in the order of the taps', async () => {
  const sent = show(question)
  expect(screen.getByText('Tippe 2 an').textContent).toBe('Tippe 2 an')
  expect(sent()).toEqual({ state: 'skipped', value: null })
  expect(names()).toEqual(['Bäume', 'Wasser', 'Dach'])
  await tap(/Dach/)
  expect(sent()).toBe('ranking_incomplete')
  await tap(/Bäume/)
  expect(sent()).toEqual({ state: 'answered', value: { ranking: ['roof', 'trees'], order: null } })
  expect(screen.getByRole('button', { name: 'Dach Platz 1', pressed: true })).toBeEnabled()
  expect(screen.getByRole('button', { name: 'Bäume Platz 2', pressed: true })).toBeEnabled()
  expect(screen.getByRole('button', { name: 'Wasser', pressed: false })).toBeDisabled()
})

it('[W1] lets the others move up when a place is taken back', async () => {
  const sent = show(question)
  await tap(/Dach/)
  await tap(/Bäume/)
  await tap(/Dach/)
  expect(screen.getByRole('button', { name: 'Bäume Platz 1' })).toBeInTheDocument()
  await tap(/Wasser/)
  expect(sent()).toMatchObject({ value: { ranking: ['trees', 'water'] } })
})

it('[W1] sends the random order in which the options were shown', async () => {
  vi.spyOn(Math, 'random').mockReturnValue(0.99)
  const sent = show({ ...question, places: 1, random: true })
  expect(names()).toEqual(['Dach', 'Wasser', 'Bäume'])
  await tap(/Wasser/)
  expect(sent()).toMatchObject({ value: { ranking: ['water'], order: ['roof', 'water', 'trees'] } })
})

it('[W2] describes a ranking with the places, also of options no longer offered', () => {
  const value = { ranking: ['old', 'roof'], order: null }
  expect(describe(question, value, say, WORDS)).toBe('1. Früher, 2. Dach')
})
