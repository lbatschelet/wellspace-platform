import type { StudioSurvey, Submission, SurveyDocument } from '@wellspace/api'
import { Badge, Icon, IconButton, SortHead, Table } from '@wellspace/design'
import { useState } from 'react'

import { nameOf } from '../editor/document'
import { formatTime } from '../ui/parts'
import { t } from '../words'
import { AnswerDetails, inWords, sayIn } from './AnswerDetails'
import { SpotButton } from './SpotButton'
import type { Decision } from './useDecision'

const APPROVAL = {
  waiting: { kind: 'neutral', label: t('Waiting') },
  approved: { kind: 'success', label: t('Approved') },
  rejected: { kind: 'warning', label: t('Rejected') },
} as const

export interface AnswerTableProps {
  items: Submission[]
  survey: StudioSurvey
  chosen: ReadonlySet<string>
  onChoose: (chosen: ReadonlySet<string>) => void
  oldestFirst: boolean
  onSort: () => void
  /** Null for those who may only look. */
  onDecide: ((decision: Decision) => void) | null
  /** While a decision is on its way. */
  busy: boolean
}

/** One line for each submission, with a column for each question. A line opens to show everything. */
export function AnswerTable(props: AnswerTableProps) {
  const { items, chosen, onChoose, oldestFirst, onSort } = props
  const { document } = props.survey
  const all = items.every((item) => chosen.has(item.id))
  const questions = document.questions.filter((question) => !question.retired)
  return (
    <div className="answer-table">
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
            <th>{t('State')}</th>
            <th>{t('Place')}</th>
            {whereabouts(document).map(({ title }) => (
              <th key={title}>{title}</th>
            ))}
            {questions.map((question) => (
              <th key={question.key} title={sayIn(document)(question.label)}>
                {sayIn(document)(question.label)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <Row
              key={item.id}
              {...{ item, questions }}
              survey={props.survey}
              chosen={chosen.has(item.id)}
              onChoose={() => {
                const next = new Set(chosen)
                if (!next.delete(item.id)) next.add(item.id)
                onChoose(next)
              }}
              onDecide={props.onDecide}
              busy={props.busy}
            />
          ))}
        </tbody>
      </Table>
    </div>
  )
}

interface RowProps extends Pick<AnswerTableProps, 'onDecide' | 'busy'> {
  item: Submission
  survey: StudioSurvey
  questions: SurveyDocument['questions']
  chosen: boolean
  onChoose: () => void
}

function Row({ item, survey, questions, chosen, onChoose, onDecide, busy }: RowProps) {
  const { document } = survey
  const [open, setOpen] = useState(false)
  const places = whereabouts(document)
  const time = formatTime(item.created_at)
  const cells = questions.map(({ key }) => {
    const answer = item.answers.find((given) => given.question === key)
    return { key, words: answer && (inWords(document, answer) ?? '–') }
  })
  return (
    <>
      <tr data-selected={chosen}>
        <td>
          <input
            type="checkbox"
            aria-label={t('Choose the answer of {time}', { time })}
            checked={chosen}
            onChange={onChoose}
          />
        </td>
        <td>
          <button
            type="button"
            className="row-toggle"
            aria-expanded={open}
            onClick={() => {
              setOpen(!open)
            }}
          >
            <Icon name="chevronDown" />
            {time}
          </button>
        </td>
        <td>
          <State {...{ item, time, onDecide, busy }} />
        </td>
        <td>
          <SpotButton item={item} survey={survey} />
        </td>
        {places.map(({ title, entries, of }) => (
          <td key={title}>{nameIn(entries, of(item), document)}</td>
        ))}
        {cells.map(({ key, words }) => (
          <td key={key} title={words}>
            {words}
          </td>
        ))}
      </tr>
      {open && (
        <tr className="row-details">
          <td colSpan={cells.length + places.length + 4}>
            <AnswerDetails item={item} survey={survey} />
          </td>
        </tr>
      )}
    </>
  )
}

/** The columns for where people were, as far as the survey has stations and floors. */
function whereabouts({ stations, floors }: SurveyDocument) {
  return [
    { title: t('Station'), entries: stations, of: ({ station }: Submission) => station },
    { title: t('Floor'), entries: floors, of: ({ floor }: Submission) => floor },
  ].filter(({ entries }) => entries.length > 0)
}

type Named = SurveyDocument['stations'][number] | SurveyDocument['floors'][number]

function nameIn(entries: readonly Named[], key: string, { default_language }: SurveyDocument): string {
  const entry = entries.find((one) => one.key === key)
  return entry ? nameOf(entry.name, default_language, key) : key
}

interface StateProps extends Pick<AnswerTableProps, 'onDecide' | 'busy'> {
  item: Submission
  time: string
}

function State({ item, time, onDecide, busy }: StateProps) {
  if (item.set_aside) return <Badge kind="neutral">{t('Set aside')}</Badge>
  return (
    <span className="row-state">
      <Badge kind={APPROVAL[item.approval].kind}>{APPROVAL[item.approval].label}</Badge>
      {onDecide && item.approval === 'waiting' && (
        <>
          <IconButton
            icon="check"
            size="small"
            kind="quiet"
            disabled={busy}
            label={t('Approve the answer of {time}', { time })}
            onClick={() => {
              onDecide({ submissions: [item.id], approval: 'approved' })
            }}
          />
          <IconButton
            icon="close"
            size="small"
            kind="quiet"
            disabled={busy}
            label={t('Reject the answer of {time}', { time })}
            onClick={() => {
              onDecide({ submissions: [item.id], approval: 'rejected' })
            }}
          />
        </>
      )}
    </span>
  )
}
