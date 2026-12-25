import type { Question } from '@wellspace/api'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it } from 'vitest'

import { QuestionField, typeOf } from '.'

const base = { key: 'q', label: { de: 'Frage' }, help: {}, retired: false }
const ends = { low: { de: 'schlecht' }, high: { de: 'gut' } }
const options = [
  { key: 'shade', label: { de: 'Schatten' }, retired: false },
  { key: 'noise', label: { de: 'Lärm' }, retired: false },
  { key: 'old', label: { de: 'Früher' }, retired: true },
]
const slider: Question = { ...base, ...ends, type: 'slider', min: 0, max: 100, step: 1 }
const influence: Question = { ...base, ...ends, type: 'influence', options }
const text: Question = { ...base, type: 'text', rows: 3, max_length: 20 }
const other = { label: { de: 'Anderes' }, max_length: 20 }
const one: Question = { ...base, type: 'choice', multiple: false, options, other }
const many: Question = { ...one, multiple: true }

/** Shows a question and returns what would be sent at this moment. */
function show(question: Question) {
  let current = typeOf(question).empty
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question, value }}
        onChange={setValue}
        say={(texts) => texts.de ?? ''}
        words={{ noNames: 'Keine Namen', otherText: 'Bitte angeben' }}
        required
        requiredLabel="nötig"
      />
    )
  }
  render(<Example />)
  return () => typeOf(question).finish(current, question)
}

it('[A16] sends an untouched slider as not touched', () => {
  expect(show(slider)()).toEqual({ state: 'untouched', value: null })
})

it('sends a tapped slider as an answer', async () => {
  const sent = show(slider)
  await userEvent.click(screen.getByRole('slider'))
  expect(sent()).toEqual({ state: 'answered', value: 50 })
})

it('offers only options that are not retired', () => {
  show(many)
  expect(screen.getAllByRole('checkbox')).toHaveLength(3)
  expect(screen.queryByText('Früher')).not.toBeInTheDocument()
})

it('takes one choice, or several', async () => {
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

it('asks for the text when “Other” is chosen', async () => {
  const sent = show(one)
  await userEvent.click(screen.getByRole('radio', { name: 'Anderes' }))
  expect(sent()).toBe('other_missing')
  await userEvent.type(screen.getByRole('textbox', { name: 'Bitte angeben' }), 'Wind')
  expect(sent()).toEqual({ state: 'answered', value: { options: [], other: 'Wind' } })
  await userEvent.click(screen.getByRole('radio', { name: 'Schatten' }))
  expect(sent()).toEqual({ state: 'answered', value: { options: ['shade'], other: null } })
})

it('rates only what was ticked', async () => {
  const sent = show(influence)
  expect(screen.queryByRole('slider')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  expect(screen.getAllByRole('slider')).toHaveLength(1)
  expect(sent()).toEqual({ state: 'answered', value: { shade: 0 } })
  await userEvent.click(screen.getByRole('checkbox', { name: 'Schatten' }))
  expect(sent()).toEqual({ state: 'skipped', value: null })
})

it('reminds people not to write names, and ignores empty texts', async () => {
  const sent = show(text)
  expect(screen.getByText('Keine Namen')).toBeInTheDocument()
  await userEvent.type(screen.getByRole('textbox'), '  ')
  expect(sent()).toEqual({ state: 'skipped', value: null })
  await userEvent.type(screen.getByRole('textbox'), 'kühl ')
  expect(sent()).toEqual({ state: 'answered', value: 'kühl' })
})
