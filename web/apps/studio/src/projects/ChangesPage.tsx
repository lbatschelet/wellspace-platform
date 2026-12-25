import { Card, Table } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { PAGE, read } from '../data'
import { formatTime, Page, Pager, useProject } from '../ui/parts'

/** “survey.published” becomes “Survey published”. */
function sentence(action: string): string {
  const words = action.replaceAll(/[._]/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export function ChangesPage() {
  const project = useProject()
  const [offset, setOffset] = useState(0)
  const { data } = useSuspenseQuery(read.changes(project.id, offset))
  return (
    <Page title="Changes">
      <Card>
        <p>Who did what and when. Nobody can edit this list.</p>
        <Table label="Changes">
          <thead>
            <tr>
              <th>Time</th>
              <th>Person</th>
              <th>Change</th>
              <th>What</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((change, index) => (
              <tr key={offset + index}>
                <td>{formatTime(change.at)}</td>
                <td>{change.person}</td>
                <td>{sentence(change.action)}</td>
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
