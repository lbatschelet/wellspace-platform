import type { Question } from '@wellspace/api'

/** Which language is being written, and which one is shown as a hint where the text is still missing. */
export interface Writing {
  language: string
  defaultLanguage: string
}

export interface EditorProps<Q extends Question> {
  question: Q
  onChange: (question: Q) => void
  writing: Writing
}
