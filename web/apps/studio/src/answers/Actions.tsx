import { unwrap } from '@wellspace/api'
import { Button, Dialog, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

const SUBMISSIONS = '/api/studio/projects/{project}/surveys/{survey}/submissions'

interface ActionsProps {
  project: string
  survey: string
  chosen: string[]
  onDone: () => void
}

/** What an owner can do with the chosen answers. */
export function Actions({ project, survey, chosen: submissions, onDone }: ActionsProps) {
  const [asking, setAsking] = useState(false)
  const params = { path: { project, survey } }
  const options = { refresh: ['project', project], onDone }
  const decide = useAction(
    (approval: 'approved' | 'rejected') =>
      unwrap(api.POST(`${SUBMISSIONS}/approval`, { params, body: { submissions, approval } })),
    options,
  )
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
      <div className="actions">
        <span>{t('{count} chosen', { count: submissions.length })}</span>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            decide.run('approved')
          }}
        >
          {t('Approve')}
        </Button>
        <Button
          size="small"
          disabled={none}
          onClick={() => {
            decide.run('rejected')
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
        <SetAsideDialog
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

function SetAsideDialog(props: { onClose: () => void; onConfirm: (reason: string) => void }) {
  const { onClose, onConfirm } = props
  const [reason, setReason] = useState('')
  const footer = (
    <Button
      kind="primary"
      disabled={!reason.trim()}
      onClick={() => {
        onConfirm(reason.trim())
      }}
    >
      {t('Set them aside')}
    </Button>
  )
  return (
    <Dialog
      title={t('Leave these answers out of the analysis?')}
      closeLabel={t('Close')}
      footer={footer}
      onClose={onClose}
    >
      <p>{t('They stay in the download, marked with your reason. You can undo this at any time.')}</p>
      <TextInput
        aria-label={t('Reason')}
        placeholder={t('Reason, for example: test by the team')}
        maxLength={500}
        value={reason}
        onChange={(event) => {
          setReason(event.target.value)
        }}
      />
    </Dialog>
  )
}
