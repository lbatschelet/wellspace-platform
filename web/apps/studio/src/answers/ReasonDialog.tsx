import { Button, Dialog, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { t } from '../words'

interface ReasonDialogProps {
  title: string
  /** What will happen. */
  explanation: string
  example: string
  confirmLabel: string
  onClose: () => void
  onConfirm: (reason: string) => void
}

/** Asks for a reason before something is done. */
export function ReasonDialog(props: ReasonDialogProps) {
  const { title, explanation, example, confirmLabel, onClose, onConfirm } = props
  const [reason, setReason] = useState('')
  const footer = (
    <Button
      kind="primary"
      disabled={!reason.trim()}
      onClick={() => {
        onConfirm(reason.trim())
      }}
    >
      {confirmLabel}
    </Button>
  )
  return (
    <Dialog title={title} closeLabel={t('Close')} footer={footer} onClose={onClose}>
      <p>{explanation}</p>
      <TextInput
        aria-label={t('Reason')}
        placeholder={example}
        maxLength={500}
        value={reason}
        onChange={(event) => {
          setReason(event.target.value)
        }}
      />
    </Dialog>
  )
}
