import type { Option } from '@wellspace/api'
import { Button, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { toKey } from './keys'
import { OptionRows, type OptionRowsProps } from './OptionRows'
import { t } from './words'

export interface OptionsEditorProps extends Pick<
  OptionRowsProps<Option>,
  'options' | 'onChange' | 'writing'
> {
  /** What the entries are called, if they are not the options of a choice. */
  words?: OptionsWords
}

interface OptionsWords extends Pick<OptionRowsProps<Option>, 'title' | 'about' | 'one'> {
  /** The name of the field that adds an entry. */
  another: string
}

const OPTIONS: OptionsWords = {
  title: t('Options'),
  about: t('Switched off options are no longer offered. Answers that use them stay.'),
  one: (n, language) => t('Option {n} ({language})', { n, language }),
  another: t('New option'),
}

/** The options of a question, each with a name. */
export function OptionsEditor({ words = OPTIONS, ...rows }: OptionsEditorProps) {
  const { another, ...names } = words
  const { options, onChange, writing } = rows
  const [name, setName] = useState('')
  const add = () => {
    if (!name.trim()) return
    const key = toKey(
      name,
      options.map((option) => option.key),
    )
    onChange([...options, { key, label: { [writing.language]: name.trim() }, retired: false }])
    setName('')
  }
  return (
    <OptionRows {...rows} {...names}>
      <form
        className="option-row"
        onSubmit={(event) => {
          event.preventDefault()
          add()
        }}
      >
        <TextInput
          aria-label={another}
          placeholder={another}
          value={name}
          onChange={(event) => {
            setName(event.target.value)
          }}
        />
        <Button type="submit" icon="plus" disabled={!name.trim()}>
          {t('Add')}
        </Button>
      </form>
    </OptionRows>
  )
}
