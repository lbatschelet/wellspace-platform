import { Button, Notice } from '@wellspace/design'
import { useCallback, useEffect, useState } from 'react'

import { forgetful } from './memory'
import type { AppProps } from './services'
import { type Opened, openSurvey } from './survey'
import { SurveyScreen, type SurveyScreenProps } from './SurveyScreen'
import { wordsAlone } from './words'

type State = Opened | { kind: 'loading' } | { kind: 'failed' }

export function App({ address, services, onReady }: AppProps) {
  const [state, setState] = useState<State>(address ? { kind: 'loading' } : { kind: 'missing' })
  const language = navigator.language
  const words = wordsAlone(language)

  const load = useCallback(() => {
    if (!address) return
    openSurvey(services.api, address.survey, language.slice(0, 2)).then(setState, () => {
      setState({ kind: 'failed' })
    })
  }, [address, language, services.api])
  useEffect(load, [load])

  if (state.kind === 'open' && address)
    return <People {...{ address, services, onReady }} survey={state.survey} others={state.others} />
  if (state.kind === 'closed') return <Message title={state.title}>{state.message}</Message>
  const report = <a href={`/studio/report?from=${window.location.pathname}`}>{words.report}</a>
  if (state.kind === 'missing')
    return (
      <Message>
        {words.notFound} {report}
      </Message>
    )
  if (state.kind === 'failed')
    return (
      <Message>
        {words.failed} {report}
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

/**
 * On a shared tablet everybody begins anew, with nothing of the one before. Unlike loading the page again, this
 * needs no internet, and what could not be sent yet is still sent.
 */
function People(props: Omit<SurveyScreenProps, 'onNextPerson'>) {
  const [person, setPerson] = useState({ number: 0, services: props.services })
  const next = () => {
    const services = { ...props.services, device: forgetful(), session: forgetful() }
    setPerson({ number: person.number + 1, services })
  }
  return (
    <SurveyScreen
      {...props}
      key={person.number}
      services={person.services}
      onNextPerson={props.address.kiosk ? next : undefined}
    />
  )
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
