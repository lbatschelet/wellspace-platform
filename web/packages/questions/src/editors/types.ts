import type { Question } from '@wellspace/api'
import type { ComponentType } from 'react'

/** Which language is being written, and which one is shown as a hint where the text is still missing. */
export interface Writing {
  language: string
  defaultLanguage: string
}

export interface EditorProps<Q extends Question> {
  question: Q
  onChange: (question: Q) => void
  writing: Writing
  pictures: PictureTools
}

/** The pictures of a project. Only the studio knows where they are kept. */
export interface PictureTools {
  /** Lets one add a picture, and gives its number. */
  Upload: ComponentType<{ label: string; onDone: (id: string) => void }>
  /** Shows a picture of the project, or says why it cannot be shown yet. */
  Stored: ComponentType<{ id: string; alt: string }>
}
