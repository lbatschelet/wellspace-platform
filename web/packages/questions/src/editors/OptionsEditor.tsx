import type { Option } from '@wellspace/api'
import { Button, Field, IconButton, SortableList, Switch, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { toKey } from './keys'
import type { Writing } from './types'
import { t } from './words'

export interface OptionsEditorProps {
  options: Option[]
  onChange: (options: Option[]) => void
  writing: Writing
  /** What the entries are called, if they are not the options of a choice. */
  words?: OptionsWords
}

interface OptionsWords {
  title: string
  about: string
  /** The name of the field for one entry. */
  one: (n: number, language: string) => string
  /** The name of the field that adds an entry. */
  another: string
}

const OPTIONS: OptionsWords = {
  title: t('Options'),
  about: t('Switched off options are no longer offered. Answers that use them stay.'),
  one: (n, language) => t('Option {n} ({language})', { n, language }),
  another: t('New option'),
}

export function moved<Item>(items: readonly Item[], from: number, to: number): Item[] {
  const rest = items.filter((_, index) => index !== from)
  return [...rest.slice(0, to), ...items.slice(from, from + 1), ...rest.slice(to)]
}

/** The options of a question: write, sort, switch off. */
export function OptionsEditor({ options, onChange, writing, words = OPTIONS }: OptionsEditorProps) {
  const [name, setName] = useState('')
  const { language, defaultLanguage } = writing
  const change = (key: string, changes: Partial<Option>) => {
    onChange(options.map((option) => (option.key === key ? { ...option, ...changes } : option)))
  }
  const add = () => {
    if (!name.trim()) return
    const key = toKey(
      name,
      options.map((option) => option.key),
    )
    onChange([...options, { key, label: { [language]: name.trim() }, retired: false }])
    setName('')
  }
  const items = options.map(({ key, label, retired }, index) => ({
    id: key,
    moveLabel: t('Move {name}, {n} of {total}', {
      name: label[defaultLanguage] ?? key,
      n: index + 1,
      total: options.length,
    }),
    content: (
      <div className="option-row">
        <TextInput
          aria-label={words.one(index + 1, language)}
          value={label[language] ?? ''}
          placeholder={label[defaultLanguage] ?? ''}
          onChange={(event) => {
            change(key, { label: { ...label, [language]: event.target.value } })
          }}
        />
        <Switch
          label={t('Offered')}
          checked={!retired}
          onChange={(on) => {
            change(key, { retired: !on })
          }}
        />
        <IconButton
          icon="close"
          kind="quiet"
          size="small"
          label={t('Remove {name}', { name: label[defaultLanguage] ?? key })}
          onClick={() => {
            onChange(options.filter((option) => option.key !== key))
          }}
        />
      </div>
    ),
  }))
  return (
    <Field label={words.title} help={words.about}>
      <SortableList
        items={items}
        onMove={(from, to) => {
          onChange(moved(options, from, to))
        }}
      />
      <form
        className="option-row"
        onSubmit={(event) => {
          event.preventDefault()
          add()
        }}
      >
        <TextInput
          aria-label={words.another}
          placeholder={words.another}
          value={name}
          onChange={(event) => {
            setName(event.target.value)
          }}
        />
        <Button type="submit" icon="plus" disabled={!name.trim()}>
          {t('Add')}
        </Button>
      </form>
    </Field>
  )
}
