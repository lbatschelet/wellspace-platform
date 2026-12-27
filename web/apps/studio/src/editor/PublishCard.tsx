import type { StudioSurvey } from '@wellspace/api'
import { Button, Card, Notice } from '@wellspace/design'
import { useQuery } from '@tanstack/react-query'

import { Link } from 'react-router'

import { read } from '../data'
import { formatTime } from '../ui/parts'
import { type Gap, gapsIn, type Spot } from './missing'
import type { Draft } from './useDraft'
import { explain, t } from '../words'

export interface PublishCardProps {
  project: string
  draft: Draft
  isOwner: boolean
  /** Leads to where something is missing. */
  onShow: (spot: Spot) => void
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
export function PublishCard({ project, draft, isOwner, onShow }: PublishCardProps) {
  const { survey } = draft
  const { data } = useQuery(read.problems(project, survey.id, survey.revision))
  // The list belongs to the saved draft, so it says nothing about unsaved changes.
  const problems = data && !draft.changed ? data.problems : []
  const latest = survey.published.at(-1)
  const current = latest !== undefined && !latest.changed && !draft.changed
  return (
    <Card>
      <div className="line">
        <span className="line-main">{summary(latest, current)}</span>
        {isOwner && (
          <Buttons draft={draft} blocked={current || problems.length > 0} published={Boolean(latest)} />
        )}
      </div>
      <Missing
        gaps={gapsIn(draft.document, problems)}
        texts={`/studio/projects/${project}/texts`}
        onShow={onShow}
      />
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
    <>
      <Button kind="primary" disabled={draft.busy || blocked} onClick={() => void draft.publish()}>
        {t('Publish')}
      </Button>
      {published && (
        <Button disabled={draft.busy} onClick={() => void draft.setOpen(!draft.survey.open)}>
          {draft.survey.open ? t('Close the survey') : t('Open it again')}
        </Button>
      )}
    </>
  )
}

interface MissingProps {
  gaps: Gap[]
  /** Address of the app's own texts, which are not written in this editor. */
  texts: string
  onShow: (spot: Spot) => void
}

function Missing({ gaps, texts, onShow }: MissingProps) {
  if (gaps.length === 0) return null
  return (
    <Notice>
      {t('Before you can publish:')}
      <ul className="problems">
        {gaps.map(({ name, problems, spot }, index) => (
          <li key={index}>
            {spot ? (
              <button
                type="button"
                className="link"
                onClick={() => {
                  onShow(spot)
                }}
              >
                {name}
              </button>
            ) : (
              <Link to={texts}>{name}</Link>
            )}
            {': '}
            {[...new Set(problems.map(explain))].join(' ')}
          </li>
        ))}
      </ul>
    </Notice>
  )
}
