import type { Text } from '@wellspace/api'
import { Field, TextArea, TextInput } from '@wellspace/design'
import type { ReactNode, Ref } from 'react'

import type { Writing } from './types'

export interface LocalTextProps {
  label: string
  help?: string
  text: Text
  onChange: (text: Text) => void
  writing: Writing
  /** Number of lines. One line without it. */
  rows?: number
  /** The input itself, if it has several lines. */
  area?: Ref<HTMLTextAreaElement>
  above?: ReactNode
  below?: ReactNode
}

/** The languages to show: the one being written, beside the default language it is translated from. */
export function side({ language, defaultLanguage }: Writing): string[] {
  return [...new Set([defaultLanguage, language])]
}

/** A text in the language being written. A translation stands beside the text it comes from. */
export function LocalText({
  label,
  help,
  text,
  onChange,
  writing,
  rows,
  area,
  above,
  below,
}: LocalTextProps) {
  const languages = side(writing)
  const inputs = languages.map((language) => {
    const written = language === writing.language
    const shared = {
      'aria-label': `${label} (${language})`,
      lang: language,
      value: text[language] ?? '',
      onChange: ({ target }: { target: { value: string } }) => {
        onChange({ ...text, [language]: target.value })
      },
    }
    return (
      <div key={language} className="local-text">
        {languages.length > 1 && <small aria-hidden>{language.toUpperCase()}</small>}
        {written && above}
        {rows ? (
          <TextArea {...shared} ref={written ? area : undefined} rows={rows} />
        ) : (
          <TextInput {...shared} />
        )}
        {written && below}
      </div>
    )
  })
  return (
    <Field label={label} help={help}>
      <div className="side-by-side">{inputs}</div>
    </Field>
  )
}
