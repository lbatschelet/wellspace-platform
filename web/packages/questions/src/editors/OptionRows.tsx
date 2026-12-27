import type { Option } from '@wellspace/api'
import { Field, IconButton, SortableList, Switch, TextInput } from '@wellspace/design'
import type { ReactNode } from 'react'

import { side } from './LocalText'
import type { Writing } from './types'
import { t } from './words'

export interface OptionRowsProps<Part extends Option> {
  options: Part[]
  onChange: (options: Part[]) => void
  writing: Writing
  title: string
  about: string
  /** The name of the field for one entry. */
  one: (n: number, language: string) => string
  /** The picture of an entry. It stands above its field. */
  picture?: (option: Part, n: number) => ReactNode
  /** What adds an entry. It stands below the others. */
  children: ReactNode
}

export function moved<Item>(items: readonly Item[], from: number, to: number): Item[] {
  const rest = items.filter((_, index) => index !== from)
  return [...rest.slice(0, to), ...items.slice(from, from + 1), ...rest.slice(to)]
}

/** What one can choose from: name, sort, switch off, remove. */
export function OptionRows<Part extends Option>(props: OptionRowsProps<Part>) {
  const { options, onChange, writing, title, about, one, picture, children } = props
  const { defaultLanguage } = writing
  const items = options.map((option, index) => {
    const { key, label, retired } = option
    const name = label[defaultLanguage] ?? key
    const change = (changes: Partial<Option>) => {
      onChange(options.with(index, { ...option, ...changes }))
    }
    return {
      id: key,
      moveLabel: t('Move {name}, {n} of {total}', { name, n: index + 1, total: options.length }),
      content: (
        <div className="option-row">
          {picture && <div className="option-picture">{picture(option, index + 1)}</div>}
          {side(writing).map((language) => (
            <TextInput
              key={language}
              aria-label={one(index + 1, language)}
              lang={language}
              value={label[language] ?? ''}
              onChange={(event) => {
                change({ label: { ...label, [language]: event.target.value } })
              }}
            />
          ))}
          <Switch
            label={t('Offered')}
            checked={!retired}
            onChange={(on) => {
              change({ retired: !on })
            }}
          />
          <IconButton
            icon="close"
            kind="quiet"
            size="small"
            label={t('Remove {name}', { name })}
            onClick={() => {
              onChange(options.toSpliced(index, 1))
            }}
          />
        </div>
      ),
    }
  })
  return (
    <Field label={title} help={about}>
      <SortableList
        items={items}
        onMove={(from, to) => {
          onChange(moved(options, from, to))
        }}
      />
      {children}
    </Field>
  )
}
