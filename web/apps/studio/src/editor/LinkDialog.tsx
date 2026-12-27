import { Button, Dialog, Field, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { addressOf, type Link } from './marks'
import { t } from '../words'

export interface LinkDialogProps {
  link: Link
  onDone: (link: Link) => void
  onClose: () => void
}

/** Asks which words lead where. */
export function LinkDialog({ link, onDone, onClose }: LinkDialogProps) {
  const [words, setWords] = useState(link.words)
  const [typed, setTyped] = useState(link.address)
  const [refused, setRefused] = useState(false)
  const done = () => {
    const address = addressOf(typed)
    if (address) onDone({ words, address })
    else setRefused(true)
  }
  const footer = (
    <>
      <Button onClick={onClose}>{t('Cancel')}</Button>
      <Button kind="primary" icon="check" onClick={done}>
        {t('Done')}
      </Button>
    </>
  )
  return (
    <Dialog title={t('Link')} closeLabel={t('Close')} onClose={onClose} footer={footer}>
      <Field label={t('Words to press')} help={t('Without any, people see the web address.')}>
        <TextInput
          aria-label={t('Words to press')}
          value={words}
          onChange={(event) => {
            setWords(event.target.value)
          }}
        />
      </Field>
      <Field
        label={t('Web address')}
        error={refused ? t('Only secure web addresses work, such as https://www.example.ch.') : undefined}
      >
        <TextInput
          aria-label={t('Web address')}
          inputMode="url"
          autoCapitalize="none"
          value={typed}
          onChange={(event) => {
            setTyped(event.target.value)
            setRefused(false)
          }}
        />
      </Field>
    </Dialog>
  )
}
