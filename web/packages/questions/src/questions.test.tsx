import type { Question } from '@wellspace/api'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it } from 'vitest'

import { noMap, WORDS } from '../../../tests/question-words'
import { describe, QuestionField, scaleOf, typeOf } from '.'

const base = { key: 'q', label: { de: 'Frage' }, help: {}, about_person: false, retired: false }
const ends = { low: { de: 'schlecht' }, high: { de: 'gut' } }
const options = [
  { key: 'shade', label: { de: 'Schatten' }, retired: false },
  { key: 'noise', label: { de: 'Lärm' }, retired: false },
  { key: 'old', label: { de: 'Früher' }, retired: true },
]
const slider: Question = { ...base, ...ends, type: 'slider', min: 0, max: 100, step: 1 }
const steps: Question = { ...base, type: 'steps', options, unsure: { de: 'Weiss nicht' } }
const influence: Question = { ...base, ...ends, type: 'influence', options }
const text: Question = { ...base, type: 'text', rows: 3, max_length: 20 }
const other = { label: { de: 'Anderes' }, max_length: 20 }
const one: Question = { ...base, type: 'choice', multiple: false, options, other }
const many: Question = { ...one, multiple: true }

/** Shows a question and returns what would be sent at this moment. */
function show(question: Question) {
  let current = typeOf(question).begin(question)
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question, value }}
        onChange={setValue}
        say={(texts) => texts.de ?? ''}
        words={WORDS}
        pointAt={noMap}
        required
        requiredLabel="nötig"
      />
    )
  }
  render(<Example />)
  return () => typeOf(question).finish(current, question)
}

it('[A16] [W1] sends an untouched slider as not touched', () => {
  expect(show(slider)()).toEqual({ state: 'untouched', value: null })
})

it('says what to do with a slider, which shows no handle yet', () => {
  show(slider)
  expect(screen.getByRole('slider')).toHaveAccessibleDescription(WORDS.sliderHint)
})

it('[W1] sends a tapped slider as an answer', async () => {
  const sent = show(slider)
  await userEvent.click(screen.getByRole('slider'))
  expect(sent()).toEqual({ state: 'answered', value: 50 })
})

it('offers only options that are not retired', () => {
  show(many)
  expect(screen.getAllByRole('checkbox')).toHaveLength(3)
  expect(screen.queryByText('Früher')).not.toBeInTheDocument()
})

it('[W1] takes one choice, or several', async () => {
  const sentOne = show(one)
  expect(sentOne()).toEqual({ state: 'skipped', value: null })
  await userEvent.click(screen.getByRole('radio', { name: 'Schatten' }))
  await userEvent.click(screen.getByRole('radio', { name: 'Lärm' }))
  expect(sentOne()).toEqual({ state: 'answered', value: { options: ['noise'], other: null } })
  const sentMany = show(many)
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  await userEvent.click(screen.getByRole('checkbox', { name: 'Lärm' }))
  expect(sentMany()).toEqual({ state: 'answered', value: { options: ['shade', 'noise'], other: null } })
})

it('[W1] takes one step of a scale, or “don’t know”', async () => {
  const sent = show(steps)
  expect(sent()).toEqual({ state: 'skipped', value: null })
  expect(screen.getAllByRole('radio').map((radio) => radio.closest('label')?.textContent)).toEqual([
    'Schatten',
    'Lärm',
    'Weiss nicht',
  ])
  for (const radio of screen.getAllByRole('radio')) expect(radio).not.toBeChecked()
  await userEvent.click(screen.getByRole('radio', { name: 'Lärm' }))
  expect(sent()).toEqual({ state: 'answered', value: { step: 'noise' } })
  await userEvent.click(screen.getByRole('radio', { name: 'Weiss nicht' }))
  expect(sent()).toEqual({ state: 'answered', value: { step: null } })
  expect(screen.getByRole('radio', { checked: true })).toBe(
    screen.getByRole('radio', { name: 'Weiss nicht' }),
  )
})

it('[W1] offers “don’t know” only if the question has it', () => {
  show({ ...steps, unsure: null })
  expect(screen.getAllByRole('radio')).toHaveLength(2)
})

it('[W1] asks for the text when “Other” is chosen', async () => {
  const sent = show(one)
  await userEvent.click(screen.getByRole('radio', { name: 'Anderes' }))
  expect(sent()).toBe('other_missing')
  await userEvent.type(screen.getByRole('textbox', { name: 'Bitte angeben' }), 'Wind')
  expect(sent()).toEqual({ state: 'answered', value: { options: [], other: 'Wind' } })
  await userEvent.click(screen.getByRole('radio', { name: 'Schatten' }))
  expect(sent()).toEqual({ state: 'answered', value: { options: ['shade'], other: null } })
})

it('[W1] rates only what was ticked', async () => {
  const sent = show(influence)
  expect(screen.queryByRole('slider')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  expect(screen.getAllByRole('slider')).toHaveLength(1)
  expect(sent()).toEqual({ state: 'answered', value: { shade: 0 } })
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  expect(sent()).toEqual({ state: 'skipped', value: null })
})

it('[W1] reminds people not to write names, and ignores empty texts', async () => {
  const sent = show(text)
  expect(screen.getByText('Keine Namen')).toBeInTheDocument()
  await userEvent.type(screen.getByRole('textbox'), '  ')
  expect(sent()).toEqual({ state: 'skipped', value: null })
  await userEvent.type(screen.getByRole('textbox'), 'kühl ')
  expect(sent()).toEqual({ state: 'answered', value: 'kühl' })
})

it('[W2] describes stored answers in the words people saw', () => {
  const german = (texts: Record<string, string>) => texts.de ?? ''
  expect(describe(slider, 80, german, WORDS)).toBe('80')
  expect(describe(text, 'kühl', german, WORDS)).toBe('kühl')
  expect(describe(steps, { step: 'old' }, german, WORDS)).toBe('Früher')
  expect(describe(steps, { step: null }, german, WORDS)).toBe('Weiss nicht')
  expect(describe({ ...steps, unsure: null }, { step: null }, german, WORDS)).toBe('')
  expect(describe(many, { options: ['noise', 'old'], other: 'Wind' }, german, WORDS)).toBe(
    'Lärm, Früher, Wind',
  )
  expect(describe(one, { options: ['shade'], other: null }, german, WORDS)).toBe('Schatten')
  expect(describe(influence, { shade: 0.5, noise: -1, old: 0 }, german, WORDS)).toBe(
    'Schatten +0.5, Lärm -1, Früher 0',
  )
  expect(describe(one, { options: ['gone'], other: null }, german, WORDS)).toBe('gone')
})

it('[W3] [Q8] only a scale colours the markers, by the place between its ends', () => {
  expect([slider, steps, influence, text, one, many].filter(scaleOf)).toEqual([slider, steps])
  const temperature: Question = { ...slider, min: 10, max: 30 }
  expect(scaleOf(temperature)).toMatchObject(ends)
  expect(scaleOf(temperature)?.at(15)).toBe(0.25)
  expect(scaleOf(temperature)?.at(null)).toBeNull()
})

it('[W3] places the steps of a scale evenly, and “don’t know” nowhere', () => {
  const scale = scaleOf(steps)
  expect(scale).toMatchObject({ named: true, low: { de: 'Schatten' }, high: { de: 'Früher' } })
  expect(['shade', 'noise', 'old', null, 'gone'].map((step) => scale?.at({ step }))).toEqual([
    0,
    0.5,
    1,
    null,
    null,
  ])
  expect(scale?.at(null)).toBeNull()
  expect(scaleOf({ ...steps, options: [] })).toMatchObject({ low: {}, high: {} })
  expect(scaleOf({ ...steps, options: options.slice(0, 1) })?.at({ step: 'shade' })).toBe(0)
})

it('[W1] takes back single choices without losing the others', async () => {
  const sent = show(many)
  const click = (name: string) => userEvent.click(screen.getByRole('checkbox', { name }))
  await click('Schatten')
  await click('Lärm')
  await click('Anderes')
  await userEvent.type(screen.getByRole('textbox', { name: 'Bitte angeben' }), 'Wind')
  await click('Schatten')
  expect(sent()).toEqual({ state: 'answered', value: { options: ['noise'], other: 'Wind' } })
  await click('Anderes')
  expect(sent()).toEqual({ state: 'answered', value: { options: ['noise'], other: null } })
})

it('[W1] sends the rating of each ticked influence', async () => {
  const sent = show(influence)
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  await userEvent.click(screen.getByRole('checkbox', { name: 'Lärm' }))
  fireEvent.change(screen.getByRole('slider', { name: 'Lärm' }), { target: { value: '-0.5' } })
  expect(sent()).toEqual({ state: 'answered', value: { shade: 0, noise: -0.5 } })
})
