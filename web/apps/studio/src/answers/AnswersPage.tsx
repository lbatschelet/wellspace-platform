import type { StudioSurvey } from '@wellspace/api'
import { Card, Empty, Segments } from '@wellspace/design'
import { typeOf } from '@wellspace/questions'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useDeferredValue, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'

import { PAGE, read, type Shelf, type Wanted } from '../data'
import { nameOf } from '../editor/document'
import { ErrorNotice, Page, Pager, useProject } from '../ui/parts'
import { t } from '../words'
import { Actions } from './Actions'
import { AnswerTable } from './AnswerTable'
import { Filters } from './Filters'
import { useDecision } from './useDecision'

const SHELVES: Record<Shelf, string> = {
  all: t('All'),
  waiting: t('Waiting'),
  approved: t('Approved'),
  rejected: t('Rejected'),
  set_aside: t('Set aside'),
}
const NAMES = Object.entries(SHELVES) as [Shelf, string][]

const EVERYTHING: Wanted = {
  ...{ shelf: 'all', search: '', oldest_first: false },
  ...{ station: null, first_day: null, last_day: null },
}

/**
 * What is listed and chosen. Whoever looks at something else begins with no choice. The controls react at once,
 * and the list stays in place until the new one is there.
 */
function useList(project: string, survey: string) {
  const [address] = useSearchParams()
  // Other pages lead to some of the answers.
  const shelf = address.get('shelf') === 'waiting' ? 'waiting' : 'all'
  const start: Wanted = { ...EVERYTHING, shelf, station: address.get('station') }
  const [asked, setAsked] = useState({ wanted: start, offset: 0 })
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set())
  const shown = useDeferredValue(asked)
  const { data } = useSuspenseQuery(read.submissions(project, survey, shown.wanted, shown.offset))
  return {
    ...{ ...asked, ...data, chosen, setChosen },
    /** Still shows what was asked for before. Nothing in it can be chosen, or it would be carried over. */
    old: shown !== asked,
    look: (change: Partial<Wanted>, offset = 0) => {
      setAsked({ wanted: { ...asked.wanted, ...change }, offset })
      setChosen(new Set())
    },
  }
}

export function AnswersPage() {
  const project = useProject()
  const { survey: id = '' } = useParams()
  const { data: survey } = useSuspenseQuery(read.survey(project.id, id))
  const list = useList(project.id, id)
  const { wanted, look } = list
  const { document } = survey
  return (
    <Page
      title={t('Answers')}
      actions={project.may_download && <Downloads {...{ project, survey, shelf: wanted.shelf }} />}
    >
      <p>
        <Link to=".." relative="path">
          {nameOf(document.title, document.default_language, survey.key)}
        </Link>
      </p>
      <Segments
        label={t('Which answers')}
        options={NAMES.map(([value, name]) => ({ value, label: `${name} (${list.shelves[value]})` }))}
        value={wanted.shelf}
        onChange={(shelf) => {
          look({ shelf })
        }}
      />
      <Filters survey={document} wanted={wanted} onChange={look} />
      {isFiltered(wanted) && project.may_download && (
        <p className="hint">{t('The download ignores the search and the filters.')}</p>
      )}
      <List {...{ project, survey, list }} />
    </Page>
  )
}

function isFiltered({ search, station, first_day, last_day }: Wanted): boolean {
  return search !== '' || [station, first_day, last_day].some((filter) => filter !== null)
}

interface ListProps {
  project: ReturnType<typeof useProject>
  survey: StudioSurvey
  list: ReturnType<typeof useList>
}

function List({ project, survey, list }: ListProps) {
  const { items, total, wanted, offset, chosen, setChosen, look } = list
  const onDone = (count: number) => {
    // They may all have moved to another list, which leaves nothing on this page.
    const emptied = wanted.shelf !== 'all' && count === items.length
    look({}, emptied ? Math.max(0, offset - PAGE) : offset)
  }
  const decide = useDecision(project.id, survey.id, onDone)
  return (
    <>
      <ErrorNotice error={decide.error} />
      {project.isOwner && (
        <Actions project={project.id} survey={survey.id} chosen={[...chosen]} onDone={onDone} />
      )}
      <div className="answer-list" inert={list.old}>
        <Card>
          {total === 0 ? (
            <NoAnswers filtered={isFiltered(wanted)} />
          ) : (
            <AnswerTable
              {...{ items, survey, chosen }}
              onChoose={setChosen}
              oldestFirst={wanted.oldest_first}
              onSort={() => {
                look({ oldest_first: !wanted.oldest_first })
              }}
              busy={decide.busy}
              onDecide={project.isOwner ? decide.run : null}
            />
          )}
          <Pager
            {...{ total, offset }}
            size={PAGE}
            oldestFirst={wanted.oldest_first}
            onChange={(from) => {
              look({}, from)
            }}
          />
        </Card>
      </div>
    </>
  )
}

interface DownloadsProps extends Omit<ListProps, 'list'> {
  shelf: Shelf
}

function Downloads({ project, survey, shelf }: DownloadsProps) {
  const address = `/api/studio/projects/${project.id}/surveys/${survey.id}/download?shelf=${shelf}`
  const files = project.isOwner && survey.document.questions.some((question) => typeOf(question).files)
  return (
    <div className="line">
      {files && <a href={`${address}&files=true`}>{t('Download with photos and recordings')}</a>}
      <a className="button-link" href={address}>
        {shelf === 'all' ? t('Download') : t('Download “{shelf}”', { shelf: SHELVES[shelf] })}
      </a>
    </div>
  )
}

function NoAnswers({ filtered }: { filtered: boolean }) {
  return filtered ? (
    <Empty title={t('Nothing found')}>{t('No answer fits the search and the filters.')}</Empty>
  ) : (
    <Empty title={t('No answers here')}>{t('They appear as soon as someone has sent one.')}</Empty>
  )
}
