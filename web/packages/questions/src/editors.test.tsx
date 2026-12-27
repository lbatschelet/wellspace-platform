import type { Question, QuestionOf } from '@wellspace/api'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'

import { scaleOf, typeOf } from '.'
import { LocalText, QUESTION_TYPES } from './editors'
import { OptionsEditor } from './editors/OptionsEditor'
import { toKey } from './editors/keys'
import type { PictureTools } from './editors/types'

/** A project with two pictures: the first press adds one of them, the second the other. */
const NUMBERS = ['0a1b2c3d-1', '4e5f6a7b-2']
const pictures: PictureTools = {
  Upload: ({ label, onDone }) => (
    <button
      type="button"
      onClick={() => {
        onDone(NUMBERS[screen.queryAllByRole('img').length % 2] ?? '')
      }}
    >
      {label}
    </button>
  ),
  Stored: ({ id, alt }) => <img src={id} alt={alt} />,
}

/** Opens the editor of a new question and returns the question as it is at this moment. */
function edit(type: Question['type'], writing = { language: 'de', defaultLanguage: 'de' }) {
  const { create, Editor } = QUESTION_TYPES[type]
  let current = create('new', { de: 'Neu' })
  function Example() {
    const [question, setQuestion] = useState(current)
    current = question
    return <Editor {...{ question, writing, pictures }} onChange={setQuestion} />
  }
  render(<Example />)
  return () => current
}

const field = (name: string) => screen.getByRole('textbox', { name })
const number = (name: string, value: number) => {
  fireEvent.change(screen.getByRole('spinbutton', { name }), { target: { value: String(value) } })
}
const addOption = async (name: string) => {
  await userEvent.type(field('New option'), `${name}{Enter}`)
}

const TYPES = Object.keys(QUESTION_TYPES) as Question['type'][]

it.each(TYPES)('[W4] a new %s has nothing answered', (type) => {
  const question = QUESTION_TYPES[type].create('new', { de: 'Neu' })
  expect(question).toMatchObject({
    type,
    key: 'new',
    label: { de: 'Neu' },
    help: {},
    about_person: false,
    retired: false,
  })
  expect(typeOf(question).finish(typeOf(question).begin(question), question)).toMatchObject({ value: null })
})

it('[W4] a new slider goes from 0 to 100 in 21 steps', () => {
  const question = edit('slider')
  expect(scaleOf(question())?.at(50)).toBe(0.5)
  expect(question()).toMatchObject({ min: 0, max: 100, step: 5 })
})

it('[W4] edits a slider', async () => {
  const question = edit('slider')
  await userEvent.type(field('Left end (de)'), 'kalt')
  await userEvent.type(field('Right end (de)'), 'heiss')
  number('Lowest value', 1)
  number('Highest value', 7)
  number('Step', 0.5)
  expect(question()).toMatchObject({ min: 1, max: 7, step: 0.5, low: { de: 'kalt' }, high: { de: 'heiss' } })
})

it('[W4] edits a choice', async () => {
  const question = edit('choice')
  await addOption(' Schatten ')
  await addOption('Lärm')
  await userEvent.click(screen.getByRole('switch', { name: 'Allow several answers' }))
  await userEvent.click(screen.getByRole('switch', { name: 'Offer “Other” with a text field' }))
  await userEvent.type(field('Label of “Other” (de)'), 'Anderes')
  expect(question()).toMatchObject({
    multiple: true,
    options: [
      { key: 'schatten', label: { de: 'Schatten' }, retired: false },
      { key: 'laerm', label: { de: 'Lärm' }, retired: false },
    ],
    other: { label: { de: 'Anderes' }, max_length: 500 },
  })
  await userEvent.click(screen.getByRole('switch', { name: 'Offer “Other” with a text field' }))
  expect(question()).toMatchObject({ other: null })
})

it('[W4] edits a labelled scale', async () => {
  const question = edit('steps')
  await addOption('kalt')
  await addOption('heiss')
  const unsure = screen.getByRole('switch', { name: 'Offer “Don’t know” below the scale' })
  expect(unsure).not.toBeChecked()
  await userEvent.click(unsure)
  await userEvent.type(field('Label of “Don’t know” (de)'), 'Weiss nicht')
  expect(question()).toMatchObject({
    options: [
      { key: 'kalt', label: { de: 'kalt' } },
      { key: 'heiss', label: { de: 'heiss' } },
    ],
    unsure: { de: 'Weiss nicht' },
  })
  await userEvent.click(unsure)
  expect(question()).toMatchObject({ unsure: null })
  expect(screen.queryByRole('textbox', { name: 'Label of “Don’t know” (de)' })).not.toBeInTheDocument()
})

it('[W4] edits a question block', async () => {
  const question = edit('block')
  const addStatement = (name: string) => userEvent.type(field('New statement'), `${name}{Enter}`)
  await addStatement('Es ist ruhig')
  await addStatement('Es ist laut')
  await userEvent.type(field('Statement 2 (de)'), ' hier')
  await addOption('nein')
  await addOption('ja')
  await userEvent.click(screen.getByRole('switch', { name: 'Offer “Don’t know” below the scale' }))
  expect(question()).toMatchObject({
    statements: [
      { key: 'es-ist-ruhig', label: { de: 'Es ist ruhig' }, retired: false },
      { key: 'es-ist-laut', label: { de: 'Es ist laut hier' }, retired: false },
    ],
    options: [{ key: 'nein' }, { key: 'ja' }],
    unsure: {},
    random: false,
  })
  await userEvent.click(screen.getByRole('switch', { name: 'Show the statements in a random order' }))
  expect(question()).toMatchObject({ random: true })
})

it('[W4] edits a ranking', async () => {
  const question = edit('ranking')
  expect(question()).toMatchObject({ places: 3, random: true })
  await addOption('Schatten')
  number('Places to give away', 2)
  await userEvent.click(screen.getByRole('switch', { name: 'Show the options in a random order' }))
  expect(question()).toMatchObject({ options: [{ key: 'schatten' }], places: 2, random: false })
})

it('[W4] edits a choice of pictures', async () => {
  const question = edit('pictures')
  expect(question()).toMatchObject({ options: [], captions: false, random: true })
  const add = () => userEvent.click(screen.getByRole('button', { name: 'Add a picture' }))
  await add()
  await add()
  expect(screen.getByRole('img', { name: 'Picture 2' })).toHaveAttribute('src', NUMBERS[1])
  await userEvent.type(field('What picture 2 shows (de)'), 'Platz')
  await userEvent.click(screen.getByRole('switch', { name: 'Show the descriptions below the pictures' }))
  await userEvent.click(screen.getByRole('switch', { name: 'Show the pictures in a random order' }))
  expect(question()).toMatchObject({
    options: [
      { key: 'picture-0a1b2c3d', label: {}, retired: false, picture: NUMBERS[0] },
      { key: 'picture-4e5f6a7b', label: { de: 'Platz' }, retired: false, picture: NUMBERS[1] },
    ],
    ...{ captions: true, random: false },
  })
})

it('[W4] takes four pictures at most, not counting those switched off', () => {
  const { create, Editor } = QUESTION_TYPES.pictures
  const show = (offered: number) => {
    const options = Array.from({ length: 5 }, (_, n) => ({
      ...{ key: `p${n}`, label: {}, picture: `${n}`, retired: n >= offered },
    }))
    const question = { ...create('new', {}), options } as Question
    const writing = { language: 'de', defaultLanguage: 'de' }
    return <Editor {...{ question, writing, pictures }} onChange={vi.fn()} />
  }
  const { rerender } = render(show(3))
  expect(screen.getByRole('button', { name: 'Add a picture' })).toBeVisible()
  expect(screen.queryByRole('status')).toBeNull()
  rerender(show(4))
  expect(screen.queryByRole('button', { name: 'Add a picture' })).toBeNull()
  expect(screen.getByRole('status')).toHaveTextContent('More than 4 pictures are hard to compare on a phone.')
})

it('[W4] edits a question about spots', async () => {
  const question = edit('spots')
  expect(question()).toMatchObject({ most: 3, reasons: true, max_length: 500 })
  number('Spots at most', 1)
  number('Longest text, in characters', 200)
  await userEvent.click(screen.getByRole('switch', { name: 'Ask why, for every spot' }))
  expect(question()).toMatchObject({ most: 1, reasons: false, max_length: 200 })
  expect(screen.queryByRole('spinbutton', { name: 'Longest text, in characters' })).toBeNull()
})

it('[W4] renames, switches off and removes options', async () => {
  const question = edit('choice')
  await addOption('Schatten')
  await addOption('Lärm')
  await userEvent.type(field('Option 1 (de)'), ' da')
  await userEvent.click(screen.getAllByRole('switch', { name: 'Offered' })[0] ?? document.body)
  await userEvent.click(screen.getByRole('button', { name: 'Remove Lärm' }))
  await addOption(' ')
  expect(question()).toMatchObject({
    options: [{ key: 'schatten', label: { de: 'Schatten da' }, retired: true }],
  })
  expect(question()).not.toMatchObject({ options: [{}, {}] })
})

it('[W4] edits an influence', async () => {
  const question = edit('influence')
  await addOption('Wind')
  await userEvent.type(field('Left end (−1) (de)'), 'stört')
  await userEvent.type(field('Right end (+1) (de)'), 'hilft')
  expect(question()).toMatchObject({
    options: [{ key: 'wind' }],
    low: { de: 'stört' },
    high: { de: 'hilft' },
  })
})

it('[W4] edits a text', () => {
  const question = edit('text')
  number('Height in lines', 5)
  number('Longest text, in characters', 200)
  expect(question()).toMatchObject({ rows: 5, max_length: 200 })
})

it('[W4] edits a photo, and says that nobody has to send one', () => {
  const question = edit('photo')
  expect(screen.getByRole('status')).toHaveTextContent('Nobody has to send a photo')
  number('Longest text, in characters', 200)
  expect(question()).toMatchObject({ max_length: 200 })
})

it('[W4] edits a voice memo, and says that nobody has to speak', async () => {
  const question = edit('voice')
  const [free, voices] = screen.getAllByRole('status')
  expect(free).toHaveTextContent('Nobody has to speak')
  expect(voices).toHaveTextContent('A voice can be recognised')
  expect(question()).toMatchObject({ max_seconds: 120, max_length: 1000 })
  const longest = screen.getByRole('combobox', { name: 'Longest recording' })
  expect(
    within(longest)
      .getAllByRole('option')
      .map((option) => option.textContent),
  ).toEqual([...['30 seconds', '60 seconds', '120 seconds', '180 seconds', '300 seconds']])
  await userEvent.selectOptions(longest, '180 seconds')
  number('Longest text, in characters', 200)
  expect(question()).toMatchObject({ max_seconds: 180, max_length: 200 })
})

it('[W4] lets a number be cleared and typed again', async () => {
  const question = edit('text')
  const lines = screen.getByRole('spinbutton', { name: 'Height in lines' })
  const before = question()
  await userEvent.clear(lines)
  expect(lines).toHaveValue(null)
  expect(question()).toEqual(before)
  await userEvent.type(lines, '7')
  expect(question()).toMatchObject({ rows: 7 })
  await userEvent.clear(lines)
  await userEvent.tab()
  expect(lines).toHaveValue(7)
})

it('[W4] sorts options, and names one without a translation by its key', async () => {
  const question = edit('choice', { language: 'fr', defaultLanguage: 'de' })
  await addOption('Ombre')
  await addOption('Vent')
  await addOption('Vent')
  await addOption('Vent')
  await userEvent.type(screen.getByRole('button', { name: 'Move vent, 2 of 4' }), '{ArrowUp}')
  const keys = () => (question() as QuestionOf<'choice'>).options.map(({ key }) => key)
  expect(keys()).toEqual(['vent', 'ombre', 'vent-2', 'vent-3'])
  // Not typed: the handle that was moved last takes the focus back a moment later.
  fireEvent.keyDown(screen.getByRole('button', { name: 'Move ombre, 2 of 4' }), { key: 'ArrowDown' })
  expect(keys()).toEqual(['vent', 'vent-2', 'ombre', 'vent-3'])
  await userEvent.clear(field('Option 1 (fr)'))
  expect(question()).toMatchObject({ options: [{ label: { fr: '' } }, {}, {}, {}] })
})

it('[W4] shows where a translation is missing, and adds no option without a name', () => {
  const writing = { language: 'fr', defaultLanguage: 'de' }
  const onChange = vi.fn()
  const options = [{ key: 'shade', label: { de: 'Schatten' }, retired: false }]
  render(<OptionsEditor {...{ options, writing, onChange }} />)
  expect(field('Option 1 (fr)')).toHaveValue('')
  expect(field('Option 1 (de)')).toHaveValue('Schatten')
  fireEvent.submit(field('New option'))
  expect(onChange).not.toHaveBeenCalled()
})

it('[W4] writes a translation beside the text it comes from', async () => {
  const question = edit('slider', { language: 'fr', defaultLanguage: 'de' })
  await userEvent.type(field('Left end (de)'), 'leise')
  await userEvent.type(field('Left end (fr)'), 'calme')
  expect(question()).toMatchObject({ low: { de: 'leise', fr: 'calme' } })
  expect(screen.getAllByText('FR')).not.toHaveLength(0)
})

it('[W4] puts tools and their result only with the language being written', () => {
  const words = { label: 'Info', text: { de: 'Hitze' }, onChange: vi.fn() }
  const around = { above: <p>Tools</p>, below: <p>Result</p> }
  const writing = { language: 'fr', defaultLanguage: 'de' }
  render(<LocalText {...words} {...around} writing={writing} rows={3} />)
  const beside = (name: string) => field(name).parentElement
  expect(beside('Info (fr)')).toHaveTextContent('FRToolsResult')
  expect(beside('Info (de)')).toHaveTextContent(/^DEHitze$/)
})

it('[W4] shows one field while the default language is written', () => {
  edit('slider', { language: 'de', defaultLanguage: 'de' })
  expect(screen.getAllByLabelText(/^Left end/)).toHaveLength(1)
  expect(screen.queryByText('DE')).toBeNull()
})

it('[W4] makes a key of any name', () => {
  expect(toKey('Wie geht’s?', [])).toBe('wie-gehts')
  expect(toKey('Größe & Äste', [])).toBe('groesse-aeste')
  expect(toKey('日本', [])).toBe('x')
  expect(toKey(`${'a'.repeat(39)} b`, [])).toBe('a'.repeat(39))
})
