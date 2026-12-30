import { Button, Field, Notice, TextInput } from '@wellspace/design'
import { studioLanguage } from '@wellspace/words'
import { useSuspenseQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { useParams } from 'react-router'

import { read } from '../data'
import { t } from '../words'

export function ErrorNotice({ error }: { error: string | null }) {
  return error ? <Notice kind="error">{error}</Notice> : null
}

/** A form with one text field, for creating or renaming something. Keeps the text if that did not work. */
export function NameForm(props: {
  label: string
  button: string
  start?: string
  mayBeEmpty?: boolean
  busy: boolean
  onSubmit: (name: string) => Promise<boolean> | undefined
}) {
  const [name, setName] = useState(props.start ?? '')
  const complete = props.mayBeEmpty === true || name.trim() !== ''
  const submit = async () => {
    const worked = (await props.onSubmit(name.trim())) ?? true
    if (worked && props.start === undefined) setName('')
  }
  return (
    <form
      className="name-form"
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
    >
      <Field label={props.label}>
        <TextInput
          aria-label={props.label}
          maxLength={200}
          value={name}
          onChange={(event) => {
            setName(event.target.value)
          }}
        />
      </Field>
      <Button type="submit" kind="primary" disabled={props.busy || !complete || name === props.start}>
        {props.button}
      </Button>
    </form>
  )
}

export function Page({
  title,
  actions,
  children,
}: {
  title: string
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <>
      <div className="page-head">
        <h1>{title}</h1>
        {actions}
      </div>
      {children}
    </>
  )
}

export function Pager(props: {
  total: number
  offset: number
  size: number
  oldestFirst?: boolean
  onChange: (offset: number) => void
}) {
  const { total, offset, size, oldestFirst = false, onChange } = props
  if (total <= size) return null
  const [back, further] = oldestFirst ? [t('Older'), t('Newer')] : [t('Newer'), t('Older')]
  return (
    <div className="pager">
      <Button
        size="small"
        disabled={offset === 0}
        onClick={() => {
          onChange(offset - size)
        }}
      >
        {back}
      </Button>
      <span>
        {t('{first}–{last} of {total}', { first: offset + 1, last: Math.min(offset + size, total), total })}
      </span>
      <Button
        size="small"
        disabled={offset + size >= total}
        onClick={() => {
          onChange(offset + size)
        }}
      >
        {further}
      </Button>
    </div>
  )
}

export function formatTime(time: string): string {
  return new Date(time).toLocaleString(`${studioLanguage()}-CH`, { dateStyle: 'medium', timeStyle: 'short' })
}

/** What reviewers can see, and only owners can change. */
export function Locked({ children }: { children: ReactNode }) {
  const { isOwner } = useProject()
  return (
    <fieldset className="editor" disabled={!isOwner}>
      {children}
    </fieldset>
  )
}

/** The project of the current page, and whether this person may change it. */
export function useProject() {
  const { project = '' } = useParams()
  const { data } = useSuspenseQuery(read.project(project))
  return { ...data, isOwner: data.role === 'owner' }
}
