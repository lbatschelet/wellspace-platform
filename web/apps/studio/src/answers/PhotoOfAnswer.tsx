import { type StoredFile, unwrap } from '@wellspace/api'
import { Button } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice, formatTime, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'
import { ReasonDialog } from './ReasonDialog'

/** The photo that came with an answer, or what became of it. */
export function PhotoOfAnswer({ file }: { file: StoredFile }) {
  if (file.state === 'arrived') return <i>{t('The photo is being prepared.')}</i>
  if (file.state === 'unreadable') return <i>{t('The photo could not be read.')}</i>
  if (file.removed_at) return <Removed file={file} at={file.removed_at} />
  return <Ready file={file} />
}

function Removed({ file, at }: { file: StoredFile; at: string }) {
  const words = [t('Photo removed: {time}', { time: formatTime(at) }), file.removed_by, file.reason]
  return <i>{words.filter(Boolean).join(' · ')}</i>
}

function Ready({ file }: { file: StoredFile }) {
  const { id: project, isOwner } = useProject()
  const [asking, setAsking] = useState(false)
  const remove = useAction(
    (reason: string) =>
      unwrap(
        api.POST('/api/studio/projects/{project}/files/{file}/removal', {
          params: { path: { project, file: file.id } },
          body: { reason },
        }),
      ),
    { refresh: ['project', project] },
  )
  const address = `/api/studio/projects/${project}/files/${file.id}`
  return (
    <div className="answer-photo">
      <a href={address} target="_blank" rel="noreferrer">
        <img src={address} alt={t('Photo of this answer')} loading="lazy" />
      </a>
      {isOwner && (
        <Button
          size="small"
          disabled={remove.busy}
          onClick={() => {
            setAsking(true)
          }}
        >
          {t('Remove photo …')}
        </Button>
      )}
      <ErrorNotice error={remove.error} />
      {asking && (
        <ReasonDialog
          title={t('Delete this photo for good?')}
          explanation={t('The answer stays, and says who removed the photo and why. You cannot undo this.')}
          example={t('Reason, for example: a face can be seen')}
          confirmLabel={t('Delete the photo')}
          onClose={() => {
            setAsking(false)
          }}
          onConfirm={(reason) => {
            setAsking(false)
            remove.run(reason)
          }}
        />
      )}
    </div>
  )
}
