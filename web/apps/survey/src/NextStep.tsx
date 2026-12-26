import { Button } from '@wellspace/design'
import type { ReactNode } from 'react'

import type { Answering } from './useAnswering'
import type { Words } from './words'

export interface NextStepProps {
  words: Words
  answering: Answering
  /** Has not answered anything yet. */
  newHere: boolean
  /** Whether the place is there. */
  ready: boolean
  onNextPerson: (() => void) | undefined
}

/** Always at the same spot: what to do now, and the button for it. Nothing while a window asks for something. */
export function NextStep({ words, answering, newHere, ready, onNextPerson }: NextStepProps) {
  const { mode } = answering
  if (mode.kind === 'consent' || mode.kind === 'answering') return null
  const cancel = (
    <Button
      onClick={() => {
        answering.look()
      }}
    >
      {words.cancel}
    </Button>
  )
  if (mode.kind === 'choosing') return <Card title={words.chooseSpot}>{cancel}</Card>
  if (mode.kind === 'confirming')
    return (
      <Card title={words.confirmTitle} help={words.confirmText}>
        {cancel}
        <Button
          kind="primary"
          onClick={() => {
            answering.confirm(mode.position)
          }}
        >
          {words.confirm}
        </Button>
      </Card>
    )
  const add = (
    <Button
      kind="primary"
      size="large"
      icon="pinAdd"
      disabled={!ready}
      onClick={() => {
        answering.open({ kind: 'choosing' })
      }}
    >
      {words.add}
    </Button>
  )
  if (!ready) return add
  if (!newHere)
    return (
      <div className="next-step-buttons">
        {add}
        {onNextPerson && (
          <Button size="large" onClick={onNextPerson}>
            {words.nextPerson}
          </Button>
        )}
      </div>
    )
  const gestures = (
    <>
      <span className="for-fingers">{words.gesturesTouch}</span>
      <span className="for-mouse">{words.gesturesMouse}</span>
    </>
  )
  return (
    <Card title={words.guide} help={gestures}>
      {add}
    </Card>
  )
}

function Card({ title, help, children }: { title: string; help?: ReactNode; children: ReactNode }) {
  return (
    <section className="next-step">
      <div aria-live="polite">
        <h2>{title}</h2>
        {help && <p>{help}</p>}
      </div>
      <div className="next-step-buttons">{children}</div>
    </section>
  )
}
