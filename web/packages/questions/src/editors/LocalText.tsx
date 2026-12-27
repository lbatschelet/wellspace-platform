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

/** A text in the language being written. The default language's version helps where it is still empty. */
export function LocalText(props: LocalTextProps) {
  const { label, help, text, onChange, writing, rows, area, above, below } = props
  const { language, defaultLanguage } = writing
  const shared = {
    'aria-label': `${label} (${language})`,
    lang: language,
    value: text[language] ?? '',
    placeholder: language === defaultLanguage ? '' : (text[defaultLanguage] ?? ''),
  }
  const write = (value: string) => {
    onChange({ ...text, [language]: value })
  }
  return (
    <Field label={label} help={help}>
      {above}
      {rows ? (
        <TextArea
          {...shared}
          ref={area}
          rows={rows}
          onChange={(event) => {
            write(event.target.value)
          }}
        />
      ) : (
        <TextInput
          {...shared}
          onChange={(event) => {
            write(event.target.value)
          }}
        />
      )}
      {below}
    </Field>
  )
}
