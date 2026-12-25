import { Button, Field, Notice, Select, TextInput } from '@wellspace/design'
import type { QueryKey } from '@tanstack/react-query'
import { useState } from 'react'

import { ErrorNotice, formatTime } from '../ui/parts'
import { useAction } from '../ui/useAction'

export type Role = 'owner' | 'reviewer'

export interface InviteFormProps {
  invite: (input: { email: string; role: Role }) => Promise<{ link: string; expires_at: string }>
  /** Whether the person gets a role in a project. */
  withRole?: boolean
  refresh?: QueryKey
}

/** Makes an invitation link to pass on. Wellspace itself sends no email. */
export function InviteForm({ invite, withRole = false, refresh }: InviteFormProps) {
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<Role>('reviewer')
  const [issued, setIssued] = useState<{ link: string; expires_at: string } | null>(null)
  const action = useAction(invite, {
    ...(refresh ? { refresh } : {}),
    onDone: (result) => {
      setIssued(result)
      setEmail('')
    },
  })
  return (
    <>
      <ErrorNotice error={action.error} />
      <form
        className="name-form"
        onSubmit={(event) => {
          event.preventDefault()
          action.run({ email, role })
        }}
      >
        <Field label="Email">
          <TextInput
            type="email"
            aria-label="Email"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
            }}
          />
        </Field>
        {withRole && (
          <Field label="Role">
            <RoleSelect label="Role" value={role} onChange={setRole} />
          </Field>
        )}
        <Button type="submit" kind="primary" disabled={action.busy || !email}>
          Create link
        </Button>
      </form>
      {issued && (
        <Notice kind="success">
          Send this link yourself. It works once, until {formatTime(issued.expires_at)}, and is not shown
          again.
          <TextInput
            aria-label="Invitation link"
            readOnly
            value={issued.link}
            onFocus={(event) => {
              event.target.select()
            }}
          />
          <Button
            size="small"
            onClick={() => {
              void navigator.clipboard.writeText(issued.link)
            }}
          >
            Copy link
          </Button>
        </Notice>
      )}
    </>
  )
}

export function RoleSelect(props: { label: string; value: Role; onChange: (role: Role) => void }) {
  return (
    <Select
      aria-label={props.label}
      value={props.value}
      onChange={(event) => {
        props.onChange(event.target.value as Role)
      }}
    >
      <option value="owner">Owner, may do everything</option>
      <option value="reviewer">Reviewer, may only look</option>
    </Select>
  )
}
