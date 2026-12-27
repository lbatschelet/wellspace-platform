import { unwrap } from '@wellspace/api'
import { Button, Card } from '@wellspace/design'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { api, read } from './data'
import { replaceAll, signIn } from './passkeys'
import { LanguageChoice } from './ui/LanguageChoice'
import { ErrorNotice } from './ui/parts'
import { ReportLink } from './ui/ReportLink'
import { useAction } from './ui/useAction'
import { t } from './words'

export interface EntranceProps {
  title: string
  /** Below everything else. */
  foot?: ReactNode
  children: ReactNode
}

export function Entrance({ title, foot = <ReportLink />, children }: EntranceProps) {
  return (
    <main className="entrance">
      <h1 className="brand">Wellspace</h1>
      <Card title={title}>
        <div className="stack">{children}</div>
      </Card>
      <LanguageChoice />
      <p className="hint">{foot}</p>
    </main>
  )
}

/** After signing in, everything read as someone else is forgotten, and so is the link that led here. */
export function useEnter() {
  const queries = useQueryClient()
  const navigate = useNavigate()
  return () => {
    queries.clear()
    void navigate('/studio', { replace: true })
  }
}

/** What a link leads to. Its secret stands behind the `#`, which browsers send to nobody. */
export function useLinkTo<Found>(what: string, look: (secret: string) => Promise<Found>) {
  const secret = useLocation().hash.slice(1)
  const queries = useQueryClient()
  const { data, isPending } = useQuery({
    queryKey: [what, secret],
    queryFn: async () => {
      // Also fetches the cookie that every later request needs.
      const { person } = await queries.query(read.session())
      return { person, found: await look(secret) }
    },
    retry: false,
  })
  return { secret, data, isPending }
}

export function LoginPage() {
  // Also fetches the cookie that every later request needs.
  useQuery(read.session())
  const login = useAction(signIn, { onDone: useEnter() })
  return (
    <Entrance title={t('Sign in')}>
      <ErrorNotice error={login.error} />
      <p>{t('Your device asks for your face, your finger or its code. There is no password.')}</p>
      <Button
        kind="primary"
        disabled={login.busy}
        onClick={() => {
          login.run(undefined)
        }}
      >
        {t('Sign in with a passkey')}
      </Button>
      <p className="hint">
        {t('Lost your passkey? Whoever runs this Wellspace can give you a new link to your account.')}
      </p>
    </Entrance>
  )
}

export function AccessPage() {
  const { secret, data, isPending } = useLinkTo('access', (secret) =>
    unwrap(api.POST('/api/studio/access', { body: { secret } })),
  )
  if (isPending) return null
  if (!data)
    return (
      <Entrance title={t('This link is no longer valid')}>
        {t('Ask whoever runs this Wellspace for a new one.')}
      </Entrance>
    )
  return (
    <Entrance title={t('Welcome, {name}', { name: data.found.name })}>
      <p>{t('Create a passkey to get into your account. Passkeys you had before stop working.')}</p>
      <NewPasskey secret={secret} />
    </Entrance>
  )
}

function NewPasskey({ secret }: { secret: string }) {
  const create = useAction(() => replaceAll(secret), { onDone: useEnter() })
  return (
    <>
      <ErrorNotice error={create.error} />
      <Button
        kind="primary"
        disabled={create.busy}
        onClick={() => {
          create.run(undefined)
        }}
      >
        {t('Create passkey')}
      </Button>
    </>
  )
}
