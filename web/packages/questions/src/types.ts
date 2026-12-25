import type { GivenAnswer, Question } from '@wellspace/api'
import type { ScaleName } from '@wellspace/design'
import type { ComponentType } from 'react'

/** Words the question types need from the app, in the participant's language. */
export interface QuestionWords {
  noNames: string
  otherText: string
}

export interface ViewProps<Q extends Question, Draft> {
  question: Q
  value: Draft
  onChange: (value: Draft) => void
  /** Picks the participant's language. */
  say: (text: Record<string, string>) => string
  words: QuestionWords
  /** Set for the question whose answer colours the markers. */
  scale?: ScaleName | undefined
}

export type Finished = Pick<GivenAnswer, 'state' | 'value'>

/** What a question type brings along for participants. */
export interface QuestionType<Q extends Question, Draft> {
  empty: Draft
  View: ComponentType<ViewProps<Q, Draft>>
  /** The answer as it is sent, or what is still wrong with it. */
  finish: (value: Draft, question: Q) => Finished | 'other_missing'
}

export const SKIPPED: Finished = { state: 'skipped', value: null }
