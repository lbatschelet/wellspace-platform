import { Card, Empty, Segments } from '@wellspace/design'
import { typeOf } from '@wellspace/questions'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { PAGE, read, type Shelf } from '../data'
import { nameOf } from '../editor/document'
import { Page, Pager, useProject } from '../ui/parts'
import { Actions } from './Actions'
import { AnswerSearch } from './AnswerSearch'
import { AnswerTable } from './AnswerTable'
import { t } from '../words'

const SHELVES: Record<Shelf, string> = {
  all: t('All'),
  waiting: t('Waiting'),
  approved: t('Approved'),
  rejected: t('Rejected'),
  set_aside: t('Set aside'),
}
const SHELF_OPTIONS = Object.entries(SHELVES).map(([value, label]) => ({ value: value as Shelf, label }))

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
  const takesFiles = survey.document.questions.some((question) => typeOf(question).files)
  const download = `/api/studio/projects/${project.id}/surveys/${id}/download?shelf=${shelf}`
  return (
    <Page
      title={t('Answers')}
      actions={
        project.may_download && (
          <div className="line">
            <a className="button-link" href={download}>
              {shelf === 'all' ? t('Download') : t('Download “{shelf}”', { shelf: SHELVES[shelf] })}
            </a>
            {project.isOwner && takesFiles && (
              <a className="button-link" href={`${download}&files=true`}>
                {t('Download with photos and recordings')}
              </a>
            )}
          </div>
        )
      }
    >
      <p>
        <Link to=".." relative="path">
          {nameOf(survey.document.title, survey.document.default_language, survey.key)}
        </Link>
      </p>
      <Segments
        label={t('Which answers')}
        options={SHELF_OPTIONS}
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
            // They may all have moved to another list, which leaves nothing on this page.
            const emptied = shelf !== 'all' && chosen.size === data.items.length
            show(shelf, emptied ? Math.max(0, offset - PAGE) : offset)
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
