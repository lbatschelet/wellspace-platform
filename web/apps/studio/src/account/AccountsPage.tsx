import { unwrap } from '@wellspace/api'
import { Button, Card, Table } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, read } from '../data'
import { usePerson } from '../Frame'
import { type Issued, IssuedLink } from '../ui/IssuedLink'
import { ErrorNotice, Page } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

const ACCOUNT = '/api/studio/accounts/{account}'

/** For administrators: everybody with an account. */
export function AccountsPage() {
  const me = usePerson()
  const { data: accounts } = useSuspenseQuery(read.accounts())
  const [issued, setIssued] = useState<{ name: string; link: Issued } | null>(null)
  const issue = useAction(
    async ({ id, name }: { id: string; name: string }) => ({
      name,
      link: await unwrap(api.POST(`${ACCOUNT}/link`, { params: { path: { account: id } } })),
    }),
    { onDone: setIssued },
  )
  const change = useAction(
    ({ id, on }: { id: string; on: boolean }) =>
      unwrap(api.PUT(ACCOUNT, { params: { path: { account: id } }, body: { is_active: on } })),
    { refresh: read.accounts().queryKey },
  )
  return (
    <Page title={t('Accounts')}>
      <Card>
        <p>
          {t(
            'If someone lost their passkey, make a new link for them. Whoever has the link gets into the account, so be sure who asks for it.',
          )}
        </p>
        <ErrorNotice error={issue.error ?? change.error} />
        {issued && <IssuedLink label={t('Link for {name}', { name: issued.name })} issued={issued.link} />}
        <Table label={t('Accounts')}>
          <thead>
            <tr>
              <th>{t('Name')}</th>
              <th>{t('Email')}</th>
              <th>{t('Actions')}</th>
            </tr>
          </thead>
          <tbody>
            {accounts.map(({ id, name, email, is_active: on }) => (
              <tr key={id}>
                <td>{name}</td>
                <td>{email}</td>
                <td className="actions">
                  {on && (
                    <Button
                      size="small"
                      disabled={issue.busy}
                      onClick={() => {
                        issue.run({ id, name })
                      }}
                    >
                      {t('New link')}
                    </Button>
                  )}
                  {id !== me.id && (
                    <Button
                      size="small"
                      kind={on ? 'danger' : 'normal'}
                      disabled={change.busy}
                      onClick={() => {
                        change.run({ id, on: !on })
                      }}
                    >
                      {on ? t('Switch off') : t('Switch on')}
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </Page>
  )
}
