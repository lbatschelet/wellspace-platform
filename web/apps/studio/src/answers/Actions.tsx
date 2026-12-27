import { unwrap } from '@wellspace/api'
import { Button } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'
import { ReasonDialog } from './ReasonDialog'
import { SUBMISSIONS, useDecision } from './useDecision'

interface ActionsProps {
  project: string
  survey: string
  chosen: string[]
  /** Says how many answers it was about. */
  onDone: (count: number) => void
}

/** What an owner can do with the chosen answers. */
export function Actions({ project, survey, chosen: submissions, onDone }: ActionsProps) {
  const [asking, setAsking] = useState(false)
  const params = { path: { project, survey } }
  const options = {
    refresh: ['project', project],
    onDone: () => {
      onDone(submissions.length)
    },
  }
  const decide = useDecision(project, survey, onDone)
  const setAside = useAction(
    (reason: string) =>
      unwrap(api.POST(`${SUBMISSIONS}/set-aside`, { params, body: { submissions, reason } })),
    options,
  )
  const takeBack = useAction(
    () => unwrap(api.POST(`${SUBMISSIONS}/take-back`, { params, body: { submissions } })),
    options,
  )
  const none = submissions.length === 0
  return (
    <>
      <ErrorNotice error={decide.error ?? setAside.error ?? takeBack.error} />
      <div className="actions answer-actions">
        <span>{t('{count} chosen', { count: submissions.length })}</span>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            decide.run({ submissions, approval: 'approved' })
          }}
        >
          {t('Approve')}
        </Button>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            decide.run({ submissions, approval: 'rejected' })
          }}
        >
          {t('Reject')}
        </Button>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            setAsking(true)
          }}
        >
          {t('Set aside …')}
        </Button>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            takeBack.run(undefined)
          }}
        >
          {t('Put back')}
        </Button>
      </div>
      {asking && (
        <ReasonDialog
          title={t('Leave these answers out of the analysis?')}
          explanation={t(
            'They stay in the download, marked with your reason. You can undo this at any time.',
          )}
          example={t('Reason, for example: test by the team')}
          confirmLabel={t('Set them aside')}
          onClose={() => {
            setAsking(false)
          }}
          onConfirm={(reason) => {
            setAsking(false)
            setAside.run(reason)
          }}
        />
      )}
    </>
  )
}
