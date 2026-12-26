import { Button, Notice } from '@wellspace/design'
import { useCallback, useEffect, useState } from 'react'

import type { AppProps } from './services'
import { type Opened, openSurvey } from './survey'
import { SurveyScreen } from './SurveyScreen'
import { wordsFor } from './words'

type State = Opened | { kind: 'loading' } | { kind: 'failed' }

export function App({ address, services, onReady }: AppProps) {
  const [state, setState] = useState<State>(address ? { kind: 'loading' } : { kind: 'missing' })
  const language = navigator.language
  const words = wordsFor(language)

  const load = useCallback(() => {
    if (!address) return
    openSurvey(services.api, address.survey, language.slice(0, 2)).then(setState, () => {
      setState({ kind: 'failed' })
    })
  }, [address, language, services.api])
  useEffect(load, [load])

  if (state.kind === 'open' && address)
    return <SurveyScreen {...{ address, services, onReady }} survey={state.survey} others={state.others} />
  if (state.kind === 'closed') return <Message title={state.title}>{words.closed}</Message>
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
