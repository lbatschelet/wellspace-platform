import { Card, Table } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { PAGE, read } from '../data'
import { formatTime, Page, Pager, useProject } from '../ui/parts'
import { actionName, t } from '../words'

export function ChangesPage() {
  const project = useProject()
  const [offset, setOffset] = useState(0)
  const { data } = useSuspenseQuery(read.changes(project.id, offset))
  return (
    <Page title={t('Changes')}>
      <Card>
        <p>{t('Who did what and when. Nobody can edit this list.')}</p>
        <Table label={t('Changes')}>
          <thead>
            <tr>
              <th>{t('Time')}</th>
              <th>{t('Person')}</th>
              <th>{t('Change')}</th>
              <th>{t('What')}</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((change, index) => (
              <tr key={offset + index}>
                <td>{formatTime(change.at)}</td>
                <td>{change.person}</td>
                <td>{actionName(change.action)}</td>
                <td>{change.subject}</td>
              </tr>
            ))}
          </tbody>
        </Table>
        <Pager total={data.total} offset={offset} size={PAGE} onChange={setOffset} />
      </Card>
    </Page>
  )
}
