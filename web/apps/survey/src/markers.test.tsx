import type { OthersAnswer, Question, Survey } from '@wellspace/api'
import { SCALES } from '@wellspace/design'
import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { AnswerSummary } from './AnswerSummary'
import { markers } from './markers'
import type { Sent } from './outbox'
import { SURVEY, words } from '../../../tests/survey-world'

const base = { help: {}, about_person: false, retired: false }
const questions: Question[] = [
  {
    ...base,
    ...{ key: 'mood', type: 'slider', min: 0, max: 100, step: 1 },
    ...{ label: { de: 'Stimmung' }, low: { de: 'schlecht' }, high: { de: 'gut' } },
  },
  { ...base, key: 'note', type: 'text', rows: 3, max_length: 100, label: { de: 'Bemerkung' } },
]
const look = { marker_question: 'mood', palette: 'default' } as const
const survey: Survey = { ...SURVEY, ...look, questions }
const position = { e: 1, n: 2, h: 3 }
const GREY = '#8b8f9c'

const theirs = (id: string, answers: Record<string, unknown>): OthersAnswer => ({
  id,
  position,
  floor: '',
  answers,
})
const mine = (id: string, state: Sent['state'], value: unknown): Sent => ({
  ...{ id, state, needsApproval: false },
  body: { visit: 'v', position, floor: '', answers: [{ question: 'mood', state: 'answered', value }] },
})

it('colours a marker by the place of the answer on the scale', () => {
  const [lowest, highest, silent] = markers(
    survey,
    null,
    [theirs('a', { mood: 0 }), theirs('b', { mood: 100 }), theirs('c', {})],
    [],
    words,
  )
  expect(lowest?.color).not.toBe(highest?.color)
  expect(SCALES.default).toContain(lowest?.color)
  expect(SCALES.default).toContain(highest?.color)
  expect(silent?.color).toBe(GREY)
})

it('keeps markers grey when no question with a scale is chosen', () => {
  const chosen = (key: string | null) =>
    markers({ ...survey, marker_question: key }, null, [theirs('a', { mood: 5, note: 'x' })], [], words)[0]
      ?.color
  expect([chosen(null), chosen('note'), chosen('gone')]).toEqual([GREY, GREY, GREY])
})

it('shows own answers once, says which still wait, and leaves out refused ones', () => {
  const own = [mine('a', 'saved', 80), mine('b', 'waiting', 80), mine('c', 'refused', 80)]
  const shown = markers(survey, null, [theirs('a', { mood: 80 }), theirs('z', { mood: 80 })], own, words)
  expect(shown.map(({ id, label, waiting }) => ({ id, label, waiting }))).toEqual([
    { id: 'z', label: words.otherSpot, waiting: undefined },
    { id: 'a', label: words.mySpot, waiting: false },
    { id: 'b', label: words.mySpot, waiting: true },
  ])
})

it('reads given answers: on a scale where there is one, otherwise in words', () => {
  const say = (text: Record<string, string>) => text.de ?? ''
  const { rerender } = render(<AnswerSummary {...{ survey, say }} answers={{ mood: 80, note: 'kühl' }} />)
  expect(screen.getByText('kühl')).toBeVisible()
  expect(screen.getByText('gut')).toBeVisible()
  rerender(<AnswerSummary {...{ survey, say }} answers={{ mood: null, note: 'kühl' }} />)
  expect(screen.queryByText('Stimmung')).toBeNull()
  rerender(
    <AnswerSummary
      survey={{ ...survey, marker_question: null }}
      say={say}
      answers={{ mood: 80, note: null }}
    />,
  )
  expect(screen.getByText('Stimmung')).toBeVisible()
})

it('[W2] reads a labelled scale in words, although it can colour the markers', () => {
  const options = [
    { key: 'cool', label: { de: 'kühl' }, retired: false },
    { key: 'hot', label: { de: 'heiss' }, retired: false },
  ]
  const heat: Question = {
    ...base,
    key: 'mood',
    type: 'steps',
    label: { de: 'Wärme' },
    options,
    unsure: null,
  }
  const answers = { mood: { step: 'hot' } }
  render(
    <AnswerSummary
      survey={{ ...survey, questions: [heat] }}
      say={(text) => text.de ?? ''}
      {...{ answers }}
    />,
  )
  expect(screen.getByText('heiss')).toBeVisible()
  expect(screen.queryByText('kühl')).toBeNull()
})

it('[W2] reads a photo by its name in the texts of the survey, and what is on no scale as it is', () => {
  const view: Question = { ...base, key: 'view', type: 'photo', label: { de: 'Aussicht' }, max_length: 100 }
  const names = { ...survey.words, photo: { de: 'Bild' } }
  const answers = { view: { photo: 'n', words: 'Ein Baum', lost: false }, mood: 'viel' }
  render(
    <AnswerSummary
      survey={{ ...survey, words: names, questions: [...questions, view] }}
      say={(text) => text.de ?? ''}
      {...{ answers }}
    />,
  )
  expect(screen.getByText('Bild: Ein Baum')).toBeVisible()
  expect(screen.getByText('viel')).toBeVisible()
})
