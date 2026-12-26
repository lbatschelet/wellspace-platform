import { type StoredFile, unwrap } from '@wellspace/api'
import { Button, Player } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice, formatTime, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'
import { ReasonDialog } from './ReasonDialog'

const FILE = '/api/studio/projects/{project}/files/{file}'

const WORDS = {
  photo: {
    arrived: t('The photo is being prepared.'),
    unreadable: t('The photo could not be read.'),
    removed: (time: string) => t('Photo removed: {time}', { time }),
    remove: t('Remove photo …'),
    title: t('Delete this photo for good?'),
    explanation: t('The answer stays, and says who removed the photo and why. You cannot undo this.'),
    example: t('Reason, for example: a face can be seen'),
    confirm: t('Delete the photo'),
  },
  voice: {
    arrived: t('The recording is being prepared.'),
    unreadable: t('The recording could not be read.'),
    removed: (time: string) => t('Recording removed: {time}', { time }),
    remove: t('Remove recording …'),
    title: t('Delete this recording for good?'),
    explanation: t('The answer stays, and says who removed the recording and why. You cannot undo this.'),
    example: t('Reason, for example: a name is mentioned'),
    confirm: t('Delete the recording'),
  },
}

/** The photo or the recording that came with an answer, or what became of it. */
export function FileOfAnswer({ file }: { file: StoredFile }) {
  const words = WORDS[file.kind]
  if (file.state === 'arrived') return <i>{words.arrived}</i>
  if (file.state === 'unreadable') return <i>{words.unreadable}</i>
  if (file.removed_at) {
    const told = [words.removed(formatTime(file.removed_at)), file.removed_by, file.reason]
    return <i>{told.filter(Boolean).join(' · ')}</i>
  }
  return (
    <div className="answer-file">
      {file.kind === 'photo' ? <Photo id={file.id} /> : <Recording id={file.id} />}
      <Removal file={file} />
    </div>
  )
}

function Photo({ id }: { id: string }) {
  const address = `/api/studio/projects/${useProject().id}/files/${id}`
  return (
    <a href={address} target="_blank" rel="noreferrer">
      <img src={address} alt={t('Photo of this answer')} loading="lazy" />
    </a>
  )
}

/** Read as a whole, and only when somebody wants to hear it: Safari plays nothing that comes in one piece. */
function Recording({ id }: { id: string }) {
  const { id: project } = useProject()
  const [sound, setSound] = useState<Blob | null>(null)
  const params = { path: { project, file: id } }
  const listen = useAction(async () => await unwrap(api.GET(FILE, { params, parseAs: 'blob' })), {
    onDone: setSound,
  })
  if (sound) return <Player sound={sound} name={t('Recording of this answer')} />
  return (
    <>
      <Button
        size="small"
        icon="play"
        disabled={listen.busy}
        onClick={() => {
          listen.run(undefined)
        }}
      >
        {t('Listen to the recording')}
      </Button>
      <ErrorNotice error={listen.error} />
    </>
  )
}

function Removal({ file }: { file: StoredFile }) {
  const { id: project, isOwner } = useProject()
  const [asking, setAsking] = useState(false)
  const words = WORDS[file.kind]
  const remove = useAction(
    (reason: string) =>
      unwrap(api.POST(`${FILE}/removal`, { params: { path: { project, file: file.id } }, body: { reason } })),
    { refresh: ['project', project] },
  )
  if (!isOwner) return null
  return (
    <>
      <Button
        size="small"
        disabled={remove.busy}
        onClick={() => {
          setAsking(true)
        }}
      >
        {words.remove}
      </Button>
      <ErrorNotice error={remove.error} />
      {asking && (
        <ReasonDialog
          title={words.title}
          explanation={words.explanation}
          example={words.example}
          confirmLabel={words.confirm}
          onClose={() => {
            setAsking(false)
          }}
          onConfirm={(reason) => {
            setAsking(false)
            remove.run(reason)
          }}
        />
      )}
    </>
  )
}
