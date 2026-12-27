import type { Submission, SurveyDocument } from '@wellspace/api'
import { Badge, SortHead, Table } from '@wellspace/design'

import { formatTime } from '../ui/parts'
import { t } from '../words'
import { AnswerDetails } from './AnswerDetails'

const APPROVAL = {
  waiting: { kind: 'neutral', label: t('Waiting') },
  approved: { kind: 'success', label: t('Approved') },
  rejected: { kind: 'warning', label: t('Rejected') },
} as const

interface AnswerTableProps {
  items: Submission[]
  survey: SurveyDocument
  chosen: ReadonlySet<string>
  onChoose: (chosen: ReadonlySet<string>) => void
  oldestFirst: boolean
  onSort: () => void
}

export function AnswerTable(props: AnswerTableProps) {
  const { items, survey, chosen, onChoose, oldestFirst, onSort } = props
  const all = items.every((item) => chosen.has(item.id))
  return (
    <Table label={t('Answers')}>
      <thead>
        <tr>
          <th>
            <input
              type="checkbox"
              aria-label={t('Choose all on this page')}
              checked={all}
              onChange={() => {
                onChoose(new Set(all ? [] : items.map((item) => item.id)))
              }}
            />
          </th>
          <SortHead sorted={oldestFirst ? 'ascending' : 'descending'} onSort={onSort}>
            {t('Time')}
          </SortHead>
          <th>{t('Answers')}</th>
          <th>{t('State')}</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id}>
            <td>
              <input
                type="checkbox"
                aria-label={t('Choose the answer of {time}', { time: formatTime(item.created_at) })}
                checked={chosen.has(item.id)}
                onChange={() => {
                  const next = new Set(chosen)
                  if (!next.delete(item.id)) next.add(item.id)
                  onChoose(next)
                }}
              />
            </td>
            <td>
              {formatTime(item.created_at)}
              {item.station && <small> · {item.station}</small>}
            </td>
            <td>
              <AnswerDetails item={item} survey={survey} />
            </td>
            <td>
              <Badge kind={APPROVAL[item.approval].kind}>{APPROVAL[item.approval].label}</Badge>
              {item.set_aside && <p>{t('Set aside: {reason}', { reason: item.set_aside })}</p>}
            </td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}
