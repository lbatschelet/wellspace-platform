import { Button } from '@wellspace/design'
import type { ReactNode } from 'react'

import type { Words } from './words'

/** What to do now, and the buttons for it. */
export function Card({ title, help, children }: { title: string; help?: ReactNode; children: ReactNode }) {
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

interface ConfirmProps {
  words: Words
  cancel: ReactNode
  onConfirm: () => void
}

/** Is it this spot? It can still be moved. */
export function Confirm({ words, cancel, onConfirm }: ConfirmProps) {
  return (
    <Card title={words.confirmTitle} help={words.confirmText}>
      {cancel}
      <Button kind="primary" onClick={onConfirm}>
        {words.confirm}
      </Button>
    </Card>
  )
}
