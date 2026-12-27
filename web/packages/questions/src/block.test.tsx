import type { QuestionOf } from '@wellspace/api'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, expect, it, vi } from 'vitest'

import { noMap, WORDS } from '../../../tests/question-words'
import { describe, QuestionField, typeOf } from '.'

const entry = (key: string, name: string, retired = false) => ({ key, label: { de: name }, retired })
const fixed: QuestionOf<'block'> = {
  ...{ key: 'sound', type: 'block', label: { de: 'Wie klingt es?' }, help: {} },
  ...{ about_person: false, retired: false, random: false },
  options: [entry('no', 'gar nicht'), entry('old', 'früher', true), entry('yes', 'völlig')],
  unsure: { de: 'Weiss nicht' },
  statements: [entry('calm', 'Ruhig'), entry('gone', 'Dumpf', true), entry('loud', 'Laut')],
}
const random = { ...fixed, random: true }
const say = (texts: Record<string, string>) => texts.de ?? ''

afterEach(() => {
  vi.restoreAllMocks()
})

/** Shows one statement of a block after another, and returns what would be sent at this moment. */
function show(first: QuestionOf<'block'>) {
  const { begin, finish, parts } = typeOf(first)
  let question = first
  let current = begin(first)
  function Example({ part }: { part: number }) {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question, value, say, part }}
        onChange={setValue}
        words={WORDS}
        pointAt={noMap}
        required={false}
        requiredLabel="nötig"
      />
    )
  }
  const { rerender } = render(<Example part={0} />)
  return {
    sent: () => finish(current, question),
    given: (part: number) => parts?.given(current, question, part),
    turnTo: (part: number, changed = question) => {
      question = changed
      rerender(<Example part={part} />)
    },
  }
}

const choose = (name: string) => userEvent.click(screen.getByRole('radio', { name }))

it('[W1] asks one statement at a time and sends a step for each', async () => {
  const { sent, given, turnTo } = show(fixed)
  expect(typeOf(fixed).parts?.count(fixed)).toBe(2)
  expect(sent()).toEqual({ state: 'skipped', value: null })
  expect(screen.getByRole('group', { name: 'Wie klingt es?' })).toBeInTheDocument()
  expect(screen.getByRole('group', { name: 'Ruhig' })).toBeInTheDocument()
  expect(screen.queryByText('Laut')).toBeNull()
  expect(screen.getAllByRole('radio')).toHaveLength(3)
  await choose('völlig')
  expect(sent()).toEqual({ state: 'answered', value: { steps: { calm: 'yes' }, order: null } })
  expect([given(0), given(1)]).toEqual([true, false])

  turnTo(1)
  expect(screen.getByRole('group', { name: 'Laut' })).toBeInTheDocument()
  for (const radio of screen.getAllByRole('radio')) expect(radio).not.toBeChecked()
  await choose('Weiss nicht')
  expect(sent()).toEqual({ state: 'answered', value: { steps: { calm: 'yes', loud: null }, order: null } })
  expect([given(0), given(1), given(2)]).toEqual([true, true, false])

  turnTo(0)
  expect(screen.getByRole('radio', { name: 'völlig' })).toBeChecked()
})

it('[W1] draws a random order once and sends it with the answer', async () => {
  const chance = vi.spyOn(Math, 'random').mockReturnValue(0.99)
  const { sent, turnTo } = show(random)
  chance.mockReturnValue(0)
  expect(screen.getByRole('group', { name: 'Laut' })).toBeInTheDocument()
  await choose('gar nicht')
  turnTo(1)
  expect(screen.getByRole('group', { name: 'Ruhig' })).toBeInTheDocument()
  expect(sent()).toEqual({ state: 'answered', value: { steps: { loud: 'no' }, order: ['loud', 'calm'] } })
})

it('[W4] shows a statement added after the order was drawn at the end', async () => {
  vi.spyOn(Math, 'random').mockReturnValue(0.99)
  const { sent, turnTo } = show(random)
  const added = { ...random, statements: [entry('new', 'Neu'), ...random.statements] }
  turnTo(2, added)
  expect(screen.getByRole('group', { name: 'Neu' })).toBeInTheDocument()
  await choose('völlig')
  expect(sent()).toMatchObject({ value: { order: ['loud', 'calm', 'new'] } })
  turnTo(3, added)
  expect(screen.queryByRole('radio')).toBeNull()
})

it('[W4] keeps the order of the question until a random one is drawn', async () => {
  const { sent, turnTo } = show(fixed)
  turnTo(0, random)
  await choose('völlig')
  expect(sent()).toMatchObject({ value: { steps: { calm: 'yes' }, order: ['calm', 'loud'] } })
})

it('[W2] describes the step of every statement in the words people saw', () => {
  const value = { steps: { calm: 'yes', gone: 'old', loud: null }, order: null }
  expect(describe(fixed, value, say, WORDS)).toBe('Ruhig: völlig, Dumpf: früher, Laut: Weiss nicht')
})
