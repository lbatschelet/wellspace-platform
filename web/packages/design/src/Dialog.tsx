import { type ReactNode, useEffect, useId, useRef } from 'react'

import { Button, IconButton } from './Button'
import type { IconName } from './Icon'

export interface DialogProps {
  title: string
  closeLabel: string
  /** Called by the close button and the Escape key. The owner decides whether it really closes. */
  onClose: () => void
  /** In the middle, or beside the 3D place so that it stays in view. On phones always a sheet from below. */
  position?: 'middle' | 'beside'
  /** Buttons that stay visible while the content scrolls. */
  footer?: ReactNode
  /** Which part of the content is shown. Another one begins at its top. */
  page?: number
  /** Steps aside without losing anything, for example while one points at a spot in the place behind it. */
  away?: boolean
  children: ReactNode
}

/** A window above the page. Its head stays visible while scrolling, so it can be closed on every screen. */
export function Dialog({
  title,
  closeLabel,
  onClose,
  position = 'middle',
  footer,
  page,
  away = false,
  children,
}: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const left = useRef<Element | null>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    if (away) return
    dialog?.showModal()
    // Back to where one was, not to the first button.
    if (left.current instanceof HTMLElement) left.current.focus()
    return () => {
      left.current = document.activeElement
      dialog?.close()
    }
  }, [away])
  return (
    <dialog
      ref={ref}
      className="ws-dialog"
      data-position={position}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <header className="ws-dialog-head">
        <h2 id={titleId}>{title}</h2>
        <IconButton icon="close" label={closeLabel} onClick={onClose} />
      </header>
      <div key={page} className="ws-dialog-body">
        {children}
      </div>
      {footer && <footer className="ws-dialog-foot">{footer}</footer>}
    </dialog>
  )
}

export interface ConfirmDialogProps {
  title: string
  children: ReactNode
  confirmLabel: string
  cancelLabel: string
  confirmIcon?: IconName
  onConfirm: () => void
  onCancel: () => void
}

/** Asks before something is lost. Closing it in any way means no. */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  cancelLabel,
  confirmIcon,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  return (
    <Dialog
      title={title}
      closeLabel={cancelLabel}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{cancelLabel}</Button>
          <Button kind="danger" icon={confirmIcon} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <p>{children}</p>
    </Dialog>
  )
}
