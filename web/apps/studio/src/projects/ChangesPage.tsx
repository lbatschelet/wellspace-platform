import type { StudioChange } from '@wellspace/api'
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
                <td>
                  {change.subject}
                  <Details of={change.details} />
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
        <Pager total={data.total} offset={offset} size={PAGE} onChange={setOffset} />
      </Card>
    </Page>
  )
}

/** What else was written down: how many answers, which version, and why. */
function Details({ of: { answers, version, reason } }: { of: StudioChange['details'] }) {
  const told = [
    Array.isArray(answers) && t('{answers} answers', { answers: answers.length }),
    typeof version === 'number' && t('Version {n}', { n: version }),
    typeof reason === 'string' && reason,
  ].filter(Boolean)
  return told.length > 0 && <p className="hint">{told.join(' · ')}</p>
}
