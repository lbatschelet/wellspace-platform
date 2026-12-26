import { unwrap } from '@wellspace/api'
import { Button, Card, Field, TextInput } from '@wellspace/design'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { useNavigate, useParams } from 'react-router'

import { api, read } from './data'
import { LanguageChoice } from './ui/LanguageChoice'
import { ErrorNotice } from './ui/parts'
import { useAction } from './ui/useAction'
import { t } from './words'

function Entrance({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="entrance">
      <p className="brand">Wellspace</p>
      <Card title={title}>{children}</Card>
      <LanguageChoice />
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
    <Entrance title={t('Sign in')}>
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault()
          login.run({ email, password })
        }}
      >
        <ErrorNotice error={login.error} />
        <Field label={t('Email')}>
          <TextInput
            type="email"
            aria-label={t('Email')}
            autoComplete="username"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
            }}
          />
        </Field>
        <SecretField
          label={t('Password')}
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
        />
        <Button type="submit" kind="primary" disabled={login.busy || !email || !password}>
          {t('Sign in')}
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
      <Entrance title={t('This invitation is no longer valid')}>
        {t('Ask the person who invited you for a new link.')}
      </Entrance>
    )
  const { email, project, invited_by: by, has_account: known } = invitation.data
  return (
    <Entrance title={project ? t('Join “{project}”', { project }) : t('Welcome to Wellspace')}>
      <p>
        {t('{person} has invited {email}.', { person: by ?? 'Wellspace', email })}{' '}
        {known ? t('Enter your password to join.') : t('Choose a password to join.')}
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
        <Field label={t('Your name')}>
          <TextInput
            aria-label={t('Your name')}
            autoComplete="name"
            value={name}
            onChange={(event) => {
              setName(event.target.value)
            }}
          />
        </Field>
      )}
      <SecretField
        label={known ? t('Password') : t('New password, at least 12 characters')}
        value={password}
        onChange={setPassword}
        autoComplete={known ? 'current-password' : 'new-password'}
      />
      <Button type="submit" kind="primary" disabled={accept.busy || !complete}>
        {t('Join')}
      </Button>
    </form>
  )
}
