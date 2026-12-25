import { unwrap } from '@wellspace/api'
import { Button, Card, Field, TextInput } from '@wellspace/design'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { useNavigate, useParams } from 'react-router'

import { api, read } from './data'
import { ErrorNotice } from './ui/parts'
import { useAction } from './ui/useAction'

function Entrance({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="entrance">
      <p className="brand">Wellspace</p>
      <Card title={title}>{children}</Card>
    </main>
  )
}

/** After signing in, everything read as someone else is forgotten. */
function useEnter() {
  const queries = useQueryClient()
  const navigate = useNavigate()
  return () => {
    queries.clear()
    void navigate('/studio')
  }
}

interface SecretFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete: 'current-password' | 'new-password'
}

export function SecretField({ label, value, onChange, autoComplete }: SecretFieldProps) {
  return (
    <Field label={label}>
      <TextInput
        type="password"
        aria-label={label}
        {...{ value, autoComplete }}
        onChange={(event) => {
          onChange(event.target.value)
        }}
      />
    </Field>
  )
}

export function LoginPage() {
  // Also fetches the cookie that every later request needs.
  useQuery(read.session())
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useAction(
    (body: { email: string; password: string }) => unwrap(api.POST('/api/studio/login', { body })),
    {
      onDone: useEnter(),
    },
  )
  return (
    <Entrance title="Sign in">
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault()
          login.run({ email, password })
        }}
      >
        <ErrorNotice error={login.error} />
        <Field label="Email">
          <TextInput
            type="email"
            aria-label="Email"
            autoComplete="username"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
            }}
          />
        </Field>
        <SecretField
          label="Password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
        />
        <Button type="submit" kind="primary" disabled={login.busy || !email || !password}>
          Sign in
        </Button>
      </form>
    </Entrance>
  )
}

const INVITATION = '/api/studio/invitations/{secret}'

export function InvitationPage() {
  const { secret = '' } = useParams()
  // Sets the cookie that protects the form.
  useQuery(read.session())
  const invitation = useQuery({
    queryKey: ['invitation', secret],
    queryFn: () => unwrap(api.GET(INVITATION, { params: { path: { secret } } })),
    retry: false,
  })
  if (invitation.isPending) return null
  if (!invitation.data)
    return (
      <Entrance title="This invitation is no longer valid">
        Ask the person who invited you for a new link.
      </Entrance>
    )
  const { email, project, invited_by: by, has_account: known } = invitation.data
  return (
    <Entrance title={project ? `Join “${project}”` : 'Welcome to Wellspace'}>
      <p>
        {by ?? 'Wellspace'} has invited {email}.{' '}
        {known ? 'Enter your password to join.' : 'Choose a password to join.'}
      </p>
      <JoinForm secret={secret} known={known} />
    </Entrance>
  )
}

function JoinForm({ secret, known }: { secret: string; known: boolean }) {
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const accept = useAction(
    (body: { name: string; password: string }) =>
      unwrap(api.POST(INVITATION, { params: { path: { secret } }, body })),
    { onDone: useEnter() },
  )
  const complete = password !== '' && (known || name.trim() !== '')
  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        accept.run({ name, password })
      }}
    >
      <ErrorNotice error={accept.error} />
      {!known && (
        <Field label="Your name">
          <TextInput
            aria-label="Your name"
            autoComplete="name"
            value={name}
            onChange={(event) => {
              setName(event.target.value)
            }}
          />
        </Field>
      )}
      <SecretField
        label={known ? 'Password' : 'New password, at least 12 characters'}
        value={password}
        onChange={setPassword}
        autoComplete={known ? 'current-password' : 'new-password'}
      />
      <Button type="submit" kind="primary" disabled={accept.busy || !complete}>
        Join
      </Button>
    </form>
  )
}
