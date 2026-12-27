import type { Position, QuestionOf } from '@wellspace/api'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'

import { WORDS } from '../../../tests/question-words'
import { describe, type PointAt, QuestionField, spotsOf, typeOf } from '.'

const question: QuestionOf<'spots'> = {
  ...{ key: 'hot', type: 'spots', label: { de: 'Wo ist es heiss?' }, help: {} },
  ...{ about_person: false, retired: false, most: 2, reasons: true, max_length: 50 },
}
const say = (texts: Record<string, string>) => texts.de ?? ''
const HERE: Position = { e: 2_681_250, n: 1_249_250, h: 402 }
const THERE: Position = { ...HERE, e: 2_681_260 }

/** Shows the question to somebody who points at these spots, one after the other. */
function show(asked: QuestionOf<'spots'>, ...spots: (Position | null)[]) {
  const pointAt = vi.fn<PointAt>(() => Promise.resolve(spots.shift() ?? null))
  let current = typeOf(asked).begin(asked)
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question: asked, value, say, pointAt }}
        onChange={setValue}
        words={WORDS}
        required={false}
        requiredLabel="nötig"
      />
    )
  }
  render(<Example />)
  return { pointAt, sent: () => typeOf(asked).finish(current, asked) }
}

const tap = (name: string) => userEvent.click(screen.getByRole('button', { name }))

it('[W1] takes spots one after the other, with a reason each', async () => {
  const { pointAt, sent } = show(question, HERE, THERE)
  expect(screen.getByText('Höchstens 2 Keine Namen')).toBeInTheDocument()
  expect(sent()).toEqual({ state: 'skipped', value: null })
  await tap('Stelle zeigen')
  expect(pointAt).toHaveBeenLastCalledWith('Wo ist es heiss?', [])
  const reason = screen.getByRole('textbox', { name: 'Stelle 1: Warum hier?' })
  expect(reason).toHaveAttribute('maxlength', '50')
  expect(reason).toHaveAttribute('placeholder', 'Warum hier?')
  await tap('Noch eine Stelle')
  expect(pointAt).toHaveBeenLastCalledWith('Wo ist es heiss?', [{ ...HERE, reason: '' }])
  await userEvent.type(reason, ' Asphalt ')
  expect(sent()).toEqual({
    state: 'answered',
    value: [
      { ...HERE, reason: 'Asphalt' },
      { ...THERE, reason: null },
    ],
  })
  // That is all there may be.
  expect(screen.queryByRole('button', { name: 'Noch eine Stelle' })).toBeNull()
})

it('[W1] lets one take a spot back', async () => {
  const { sent } = show(question, HERE, THERE)
  await tap('Stelle zeigen')
  await tap('Noch eine Stelle')
  await tap('Stelle 1 weg')
  expect(sent()).toMatchObject({ value: [THERE] })
  expect(screen.getByRole('group', { name: 'Stelle 1' })).toBeInTheDocument()
  expect(screen.queryByRole('group', { name: 'Stelle 2' })).toBeNull()
})

it('[W1] keeps the answer when somebody gives up pointing', async () => {
  const { sent } = show(question, null)
  await tap('Stelle zeigen')
  expect(sent()).toEqual({ state: 'skipped', value: null })
  expect(screen.queryByRole('textbox')).toBeNull()
})

it('[W1] asks for one spot without a reason', async () => {
  const bare = { ...question, most: 1, reasons: false }
  const { sent } = show(bare, HERE)
  expect(typeOf(bare).reminder?.(WORDS, bare)).toBe('')
  await tap('Stelle zeigen')
  expect(screen.queryByRole('textbox')).toBeNull()
  expect(screen.queryByRole('button', { name: /zeigen|Noch/ })).toBeNull()
  expect(sent()).toEqual({ state: 'answered', value: [{ ...HERE, reason: null }] })
})

it('[W2] describes spots by their reasons', () => {
  const value = [
    { ...HERE, reason: 'Asphalt' },
    { ...THERE, reason: null },
  ]
  expect(describe(question, value, say, WORDS)).toBe('Stelle 1: Asphalt, Stelle 2')
  expect(spotsOf(question, value)).toEqual(value)
  expect(spotsOf(question, null)).toEqual([])
  const text: QuestionOf<'text'> = { ...question, type: 'text', rows: 3 }
  expect(spotsOf(text, 'Asphalt')).toEqual([])
})
