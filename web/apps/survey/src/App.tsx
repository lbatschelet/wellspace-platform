import type { Api } from '@wellspace/api'
import { Button, Notice } from '@wellspace/design'
import type { CreateViewer } from '@wellspace/viewer'
import { useCallback, useEffect, useState } from 'react'

import type { Address } from './address'
import type { Memory } from './memory'
import type { Outbox } from './outbox'
import { type Opened, openSurvey } from './survey'
import { SurveyScreen } from './SurveyScreen'
import { wordsFor } from './words'

export interface Services {
  api: Api
  createViewer: CreateViewer
  /** Kept on this device. */
  device: Memory
  /** Kept until the browser tab closes. */
  session: Memory
}

export interface AppProps {
  address: Address | null
  services: Services
  /** Called once the survey is shown. Returns what to do when it is left. */
  onReady?: ((outbox: Outbox) => () => void) | undefined
}

type State = Opened | { kind: 'loading' } | { kind: 'failed' }

export function App({ address, services, onReady }: AppProps) {
  const [state, setState] = useState<State>(address ? { kind: 'loading' } : { kind: 'missing' })
  const language = navigator.language
  const words = wordsFor(language)

  const load = useCallback(() => {
    if (!address) return
    openSurvey(services.api, address.survey).then(setState, () => {
      setState({ kind: 'failed' })
    })
  }, [address, services.api])
  useEffect(load, [load])

  if (state.kind === 'open' && address)
    return <SurveyScreen {...{ address, services, onReady }} survey={state.survey} others={state.others} />
  if (state.kind === 'closed')
    return (
      <Message title={state.title[language.slice(0, 2)] ?? Object.values(state.title)[0]}>
        {words.closed}
      </Message>
    )
  if (state.kind === 'missing') return <Message>{words.notFound}</Message>
  if (state.kind === 'failed')
    return (
      <Message>
        {words.failed}
        <Button
          kind="primary"
          onClick={() => {
            setState({ kind: 'loading' })
            load()
          }}
        >
          {words.retry}
        </Button>
      </Message>
    )
  return null
}

function Message({
  title = 'Wellspace',
  children,
}: {
  title?: string | undefined
  children: React.ReactNode
}) {
  return (
    <main className="message">
      <h1>{title}</h1>
      <Notice>{children}</Notice>
    </main>
  )
}
