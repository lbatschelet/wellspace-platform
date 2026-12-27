import { Button, Field, Select, TextInput } from '@wellspace/design'
import type { QueryKey } from '@tanstack/react-query'
import { useState } from 'react'

import { type Issued, IssuedLink } from '../ui/IssuedLink'
import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

export type Role = 'owner' | 'reviewer'

export const ROLES: Record<Role, string> = { owner: t('Owner'), reviewer: t('Reviewer') }

export interface InviteFormProps {
  invite: (input: { email: string; role: Role }) => Promise<Issued>
  /** Whether the person gets a role in a project. */
  withRole?: boolean
  refresh?: QueryKey
}

/** Makes an invitation link to pass on. */
export function InviteForm({ invite, withRole = false, refresh }: InviteFormProps) {
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<Role>('reviewer')
  const [issued, setIssued] = useState<Issued | null>(null)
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
        <Field label={t('Email')}>
          <TextInput
            type="email"
            aria-label={t('Email')}
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
            }}
          />
        </Field>
        {withRole && (
          <Field label={t('Role')}>
            <RoleSelect label={t('Role')} value={role} onChange={setRole} />
          </Field>
        )}
        <Button type="submit" kind="primary" disabled={action.busy || !email}>
          {t('Create link')}
        </Button>
      </form>
      {issued && <IssuedLink label={t('Invitation link')} issued={issued} />}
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
      <option value="owner">{t('Owner, may do everything')}</option>
      <option value="reviewer">{t('Reviewer, may only look')}</option>
    </Select>
  )
}
