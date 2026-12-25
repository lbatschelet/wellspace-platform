import type { Option } from '@wellspace/api'
import { Button, Field, IconButton, SortableList, Switch, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { toKey } from './keys'
import type { Writing } from './types'

export interface OptionsEditorProps {
  options: Option[]
  onChange: (options: Option[]) => void
  writing: Writing
}

export function moved<Item>(items: readonly Item[], from: number, to: number): Item[] {
  const rest = items.filter((_, index) => index !== from)
  return [...rest.slice(0, to), ...items.slice(from, from + 1), ...rest.slice(to)]
}

/** The options of a question: write, sort, switch off. */
export function OptionsEditor({ options, onChange, writing }: OptionsEditorProps) {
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
    moveLabel: `Move ${label[defaultLanguage] ?? key}, ${index + 1} of ${options.length}`,
    content: (
      <div className="option-row">
        <TextInput
          aria-label={`Option ${index + 1} (${language})`}
          value={label[language] ?? ''}
          placeholder={label[defaultLanguage] ?? ''}
          onChange={(event) => {
            change(key, { label: { ...label, [language]: event.target.value } })
          }}
        />
        <Switch
          label="Offered"
          checked={!retired}
          onChange={(on) => {
            change(key, { retired: !on })
          }}
        />
        <IconButton
          icon="close"
          kind="quiet"
          size="small"
          label={`Remove ${label[defaultLanguage] ?? key}`}
          onClick={() => {
            onChange(options.filter((option) => option.key !== key))
          }}
        />
      </div>
    ),
  }))
  return (
    <Field label="Options" help="Switched off options are no longer offered. Answers that use them stay.">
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
          aria-label="New option"
          placeholder="New option"
          value={name}
          onChange={(event) => {
            setName(event.target.value)
          }}
        />
        <Button type="submit" icon="plus" disabled={!name.trim()}>
          Add
        </Button>
      </form>
    </Field>
  )
}
