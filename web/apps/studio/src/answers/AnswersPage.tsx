import { type Submission, type SurveyDocument, textIn } from '@wellspace/api'
import { Badge, Card, Empty, Segments, Table } from '@wellspace/design'
import { describe } from '@wellspace/questions'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useParams } from 'react-router'

import { PAGE, read, type Shelf } from '../data'
import { formatTime, Page, Pager, useProject } from '../ui/parts'
import { Actions } from './Actions'
import { AnswerSearch } from './AnswerSearch'
import { t } from '../words'

const SHELVES: { value: Shelf; label: string }[] = [
  { value: 'all', label: t('All') },
  { value: 'waiting', label: t('Waiting') },
  { value: 'approved', label: t('Approved') },
  { value: 'rejected', label: t('Rejected') },
  { value: 'set_aside', label: t('Set aside') },
]
const APPROVAL = {
  waiting: { kind: 'neutral', label: t('Waiting') },
  approved: { kind: 'success', label: t('Approved') },
  rejected: { kind: 'warning', label: t('Rejected') },
} as const
const STATES = { answered: t('Answered'), skipped: t('Not answered'), untouched: t('Not touched') }

function labelOf(shelf: Shelf): string {
  return SHELVES.find(({ value }) => value === shelf)?.label ?? shelf
}

export function AnswersPage() {
  const project = useProject()
  const { survey: id = '' } = useParams()
  const { data: survey } = useSuspenseQuery(read.survey(project.id, id))
  const [shelf, setShelf] = useState<Shelf>('all')
  const [offset, setOffset] = useState(0)
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set())
  const [words, setWords] = useState('')
  const { data } = useSuspenseQuery(read.submissions(project.id, id, shelf, words, offset))
  const show = (next: Shelf, from: number) => {
    setShelf(next)
    setOffset(from)
    setChosen(new Set())
  }
  const download = `/api/studio/projects/${project.id}/surveys/${id}/download?shelf=${shelf}`
  return (
    <Page
      title={t('Answers')}
      actions={
        project.may_download && (
          <a className="button-link" href={download}>
            {shelf === 'all' ? t('Download') : t('Download “{shelf}”', { shelf: labelOf(shelf) })}
          </a>
        )
      }
    >
      <Segments
        label={t('Which answers')}
        options={SHELVES}
        value={shelf}
        onChange={(next) => {
          show(next, 0)
        }}
      />
      <AnswerSearch
        onSearch={(next) => {
          setWords(next)
          show(shelf, 0)
        }}
      />
      {project.isOwner && (
        <Actions
          project={project.id}
          survey={id}
          chosen={[...chosen]}
          onDone={() => {
            setChosen(new Set())
          }}
        />
      )}
      <Card>
        {data.total === 0 ? (
          <NoAnswers searched={words !== ''} />
        ) : (
          <AnswerTable items={data.items} survey={survey.document} chosen={chosen} onChoose={setChosen} />
        )}
        <Pager
          total={data.total}
          offset={offset}
          size={PAGE}
          onChange={(from) => {
            show(shelf, from)
          }}
        />
      </Card>
    </Page>
  )
}

function NoAnswers({ searched }: { searched: boolean }) {
  return searched ? (
    <Empty title={t('Nothing found')}>{t('No answer contains all these words.')}</Empty>
  ) : (
    <Empty title={t('No answers here')}>{t('They appear as soon as someone has sent one.')}</Empty>
  )
}

interface AnswerTableProps {
  items: Submission[]
  survey: SurveyDocument
  chosen: ReadonlySet<string>
  onChoose: (chosen: ReadonlySet<string>) => void
}

function AnswerTable({ items, survey, chosen, onChoose }: AnswerTableProps) {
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
          <th>{t('Time')}</th>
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
              <AnswerList item={item} survey={survey} />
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

function AnswerList({ item, survey }: { item: Submission; survey: SurveyDocument }) {
  const say = (text: Record<string, string>) => textIn(text, survey.default_language, survey.default_language)
  return (
    <dl className="answers">
      {item.answers.map((answer) => {
        const question = survey.questions.find((entry) => entry.key === answer.question)
        const given = question && answer.state === 'answered'
        return (
          <div key={answer.question}>
            <dt>{question ? say(question.label) : answer.question}</dt>
            <dd>{given ? describe(question, answer.value, say) : <i>{STATES[answer.state]}</i>}</dd>
          </div>
        )
      })}
    </dl>
  )
}
