import { unwrap } from '@wellspace/api'
import { Button, Card, Notice } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'

import { api, read } from '../data'
import { addAnother } from '../passkeys'
import { ErrorNotice, formatTime, Page } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

/** How the person who is signed in gets into their own account. */
export function PasskeysPage() {
  const { data: passkeys } = useSuspenseQuery(read.passkeys())
  const refresh = read.passkeys().queryKey
  const add = useAction(addAnother, { refresh })
  const remove = useAction(
    (passkey: string) =>
      unwrap(api.DELETE('/api/studio/passkeys/{passkey}', { params: { path: { passkey } } })),
    { refresh },
  )
  const only = passkeys.length === 1
  return (
    <Page title={t('Your account')}>
      <Card title={t('Passkeys')}>
        <ErrorNotice error={add.error ?? remove.error} />
        {only && <Notice>{t('Add a second passkey on another device, in case you lose this one.')}</Notice>}
        {passkeys.map(({ id, created_at: created, used_at: used }) => (
          <div key={id} className="line">
            <span>
              {used
                ? t('Created {created}, last used {used}', {
                    created: formatTime(created),
                    used: formatTime(used),
                  })
                : t('Created {created}, not used since', { created: formatTime(created) })}
            </span>
            {!only && (
              <Button
                size="small"
                kind="danger"
                disabled={remove.busy}
                onClick={() => {
                  remove.run(id)
                }}
              >
                {t('Remove')}
              </Button>
            )}
          </div>
        ))}
        <Button
          disabled={add.busy}
          onClick={() => {
            add.run(undefined)
          }}
        >
          {t('Add a passkey')}
        </Button>
      </Card>
    </Page>
  )
}
