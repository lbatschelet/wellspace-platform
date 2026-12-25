import { type ReactNode, useEffect, useId, useRef } from 'react'

import { Button } from './Button'

export interface DialogProps {
  title: string
  closeLabel: string
  /** Called by the close button and the Escape key. The owner decides whether it really closes. */
  onClose: () => void
  children: ReactNode
}

/** A window above the page. Its head stays visible while scrolling, so it can be closed on every screen. */
export function Dialog({ title, closeLabel, onClose, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => {
      dialog?.close()
    }
  }, [])
  return (
    <dialog
      ref={ref}
      className="ws-dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <header className="ws-dialog-head">
        <h2 id={titleId}>{title}</h2>
        <Button kind="quiet" aria-label={closeLabel} onClick={onClose}>
          ✕
        </Button>
      </header>
      <div className="ws-dialog-body">{children}</div>
    </dialog>
  )
}
