import { Button, Notice, TextInput } from '@wellspace/design'

import { t } from '../words'
import { formatTime } from './parts'

export interface Issued {
  link: string
  expires_at: string
}

/** A link that was just made, to pass on. Wellspace itself sends no email. */
export function IssuedLink({ label, issued }: { label: string; issued: Issued }) {
  return (
    <Notice kind="success">
      {t('Send this link yourself. It works once, until {time}, and is not shown again.', {
        time: formatTime(issued.expires_at),
      })}
      <TextInput
        aria-label={label}
        readOnly
        value={issued.link}
        onFocus={(event) => {
          event.target.select()
        }}
      />
      <Button
        size="small"
        onClick={() => {
          void navigator.clipboard.writeText(issued.link)
        }}
      >
        {t('Copy link')}
      </Button>
    </Notice>
  )
}
