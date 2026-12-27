import type { GivenAnswer, Position, Question, Text } from '@wellspace/api'
import type { ComponentType } from 'react'

/** Words the question types need from the app, in the participant's language. */
interface QuestionWords {
  noNames: string
  otherText: string
  photo: string
  photoChoose: string
  photoFailed: string
  photoHint: string
  photoReading: string
  photoRemove: string
  photoTake: string
  photoWords: string
  rankingHint: string
  rankingPlace: string
  sliderHint: string
  spotsAnother: string
  spotsMost: string
  spotsName: string
  spotsPoint: string
  spotsRemove: string
  spotsWhy: string
  voice: string
  voiceDenied: string
  voiceFailed: string
  voiceHint: string
  voiceRecord: string
  voiceRemove: string
  voiceRunning: string
  voiceStop: string
  voiceWords: string
}

/** Lets the person point at a spot in the 3D place. Null: they gave it up. */
export type PointAt = (title: string, others: readonly Position[]) => Promise<Position | null>

export interface ViewProps<Q extends Question, Draft> {
  question: Q
  value: Draft
  onChange: (value: Draft) => void
  say: Say
  words: QuestionWords
  /** On a shared device: no photos and no recordings, only words. */
  textOnly?: boolean | undefined
  pointAt: PointAt
  /** Which part is shown, for types that are asked in several parts. */
  part?: number | undefined
}

/** Picks the reader's language. */
export type Say = (text: Text) => string

export interface AnswerScale {
  /** What the two ends are called. */
  low: Text
  high: Text
  /** Where a stored answer stands, from 0 to 1. Null without an answer. */
  at: (value: unknown) => number | null
  /** Its places have names. Then an answer is read by its name, not as a spot between two ends. */
  named: boolean
}

export type Finished = Pick<GivenAnswer, 'state' | 'value'>

/** What keeps an answer from being sent. */
export type Unfinished = 'other_missing' | 'photo_reading' | 'ranking_incomplete' | 'voice_running'

/** A file that belongs to an answer. It is sent before the answer, which only names its number. */
export interface Attachment {
  number: string
  content: Blob
  /** The answer instead, if the file cannot be sent. */
  without: unknown
}

export type AnswerNames = Pick<QuestionWords, 'photo' | 'spotsName' | 'voice'>

/** What a question type brings along for participants. */
export interface QuestionType<Q extends Question, Draft> {
  /** The answer before anybody gave one. */
  begin: (question: Q) => Draft
  View: ComponentType<ViewProps<Q, Draft>>
  /** The answer as it is sent, or what is still wrong with it. */
  finish: (value: Draft, question: Q) => Finished | Unfinished
  /** Only types that are asked in several parts have this. Every part gets a screen of its own. */
  parts?: {
    count: (question: Q) => number
    /** Whether there is an answer to this part. */
    given: (value: Draft, question: Q, part: number) => boolean
  }
  /** Only types that take files have this. */
  files?: (value: Draft) => Attachment[]
  /** A stored answer in words. `names` says what stands for what words cannot show. */
  describe: (question: Q, value: unknown, say: Say, names: AnswerNames) => string
  /** Only types whose answers point at spots have this. In the order in which `describe` numbers them. */
  spots?: (value: unknown) => readonly Position[] | null
  /** Only types with a scale have this. Markers can take their colour from it. */
  scale?: (question: Q) => AnswerScale
  /** Help that every question of this type gets, below its own. */
  reminder?: (words: QuestionWords, question: Q) => string
}

export const SKIPPED: Finished = { state: 'skipped', value: null }
