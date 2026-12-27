import { unwrap } from '@wellspace/api'
import { Button, Field, TextInput } from '@wellspace/design'
import { type ReactNode, useState } from 'react'

import { api } from './data'
import { join, signIn } from './passkeys'
import { ErrorNotice } from './ui/parts'
import { useAction } from './ui/useAction'
import { t } from './words'
import { Entrance, useEnter, useLinkTo } from './Entrance'

export function InvitationPage() {
  const { secret, data, isPending } = useLinkTo('invitation', (secret) =>
    unwrap(api.POST('/api/studio/invitation', { body: { secret } })),
  )
  if (isPending) return null
  if (!data)
    return (
      <Entrance title={t('This invitation is no longer valid')}>
        {t('Ask the person who invited you for a new link.')}
      </Entrance>
    )
  const { email, project, invited_by: by, has_account: known } = data.found
  return (
    <Entrance title={project ? t('Join “{project}”', { project }) : t('Welcome to Wellspace')}>
      <p>{t('{person} has invited {email}.', { person: by ?? 'Wellspace', email })}</p>
      {known ? (
        <Member secret={secret} signedIn={data.person?.email === email} />
      ) : (
        <Newcomer secret={secret} />
      )}
    </Entrance>
  )
}

/** Has an account already, and may be signed in to it. */
function Member({ secret, signedIn }: { secret: string; signedIn: boolean }) {
  const accept = useAction(
    async () => {
      if (!signedIn) await signIn()
      return unwrap(api.POST('/api/studio/invitation/member', { body: { secret } }))
    },
    { onDone: useEnter() },
  )
  return (
    <JoinForm action={accept} button={signedIn ? t('Join') : t('Sign in with a passkey')}>
      {!signedIn && <p>{t('You already have an account. Sign in to join.')}</p>}
    </JoinForm>
  )
}

function Newcomer({ secret }: { secret: string }) {
  const [name, setName] = useState('')
  const create = useAction(() => join(secret, name), { onDone: useEnter() })
  return (
    <JoinForm action={create} button={t('Create passkey and join')} incomplete={name.trim() === ''}>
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
      <p>
        {t(
          'You sign in with a passkey instead of a password. Your device or password manager keeps it and asks for your face, your finger or a code.',
        )}
      </p>
    </JoinForm>
  )
}

interface JoinFormProps {
  action: { run: (input: undefined) => void; busy: boolean; error: string | null }
  button: string
  incomplete?: boolean
  children: ReactNode
}

function JoinForm({ action, button, incomplete = false, children }: JoinFormProps) {
  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        action.run(undefined)
      }}
    >
      <ErrorNotice error={action.error} />
      {children}
      <Button type="submit" kind="primary" disabled={action.busy || incomplete}>
        {button}
      </Button>
    </form>
  )
}
