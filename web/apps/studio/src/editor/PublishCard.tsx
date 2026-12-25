import type { Problem, StudioSurvey } from '@wellspace/api'
import { Button, Card, Notice } from '@wellspace/design'
import { useQuery } from '@tanstack/react-query'

import { read } from '../data'
import { formatTime } from '../ui/parts'
import type { Draft } from './useDraft'
import { explain, t } from '../words'

export interface PublishCardProps {
  project: string
  draft: Draft
  isOwner: boolean
}

type Published = StudioSurvey['published'][number]

function summary(latest: Published | undefined, current: boolean): string {
  if (!latest) return t('Nobody can see this survey yet.')
  const seen = t('Participants see version {n}, published {time}.', {
    n: latest.number,
    time: formatTime(latest.at),
  })
  return current ? seen : `${seen} ${t('Your later changes are not visible to them yet.')}`
}

/** What participants see now, what is missing, and the button that puts the draft online. */
export function PublishCard({ project, draft, isOwner }: PublishCardProps) {
  const { survey } = draft
  const { data } = useQuery(read.problems(project, survey.id, survey.revision))
  // The list belongs to the saved draft, so it says nothing about unsaved changes.
  const problems = data && !draft.changed ? data.problems : []
  const latest = survey.published.at(-1)
  const current = latest !== undefined && !latest.changed && !draft.changed
  return (
    <Card title={t('Publish')}>
      <p>{summary(latest, current)}</p>
      <Problems problems={problems} />
      {isOwner && (
        <Buttons draft={draft} blocked={current || problems.length > 0} published={Boolean(latest)} />
      )}
    </Card>
  )
}

interface ButtonsProps {
  draft: Draft
  blocked: boolean
  published: boolean
}

function Buttons({ draft, blocked, published }: ButtonsProps) {
  return (
    <div className="line">
      <Button kind="primary" disabled={draft.busy || blocked} onClick={() => void draft.publish()}>
        {t('Publish')}
      </Button>
      {published && (
        <Button disabled={draft.busy} onClick={() => void draft.setOpen(!draft.survey.open)}>
          {draft.survey.open ? t('Close the survey') : t('Open it again')}
        </Button>
      )}
    </div>
  )
}

function Problems({ problems }: { problems: Problem[] }) {
  if (problems.length === 0) return null
  return (
    <Notice>
      {t('Before you can publish:')}
      <ul className="problems">
        {problems.map((problem) => (
          <li key={problem.code + problem.where}>
            {explain(problem)} <small>{problem.where}</small>
          </li>
        ))}
      </ul>
    </Notice>
  )
}
