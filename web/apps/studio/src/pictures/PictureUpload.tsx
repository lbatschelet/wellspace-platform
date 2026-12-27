import { unwrap } from '@wellspace/api'
import { PicturePick } from '@wellspace/design'
import { useEffect, useRef } from 'react'

import { api } from '../data'
import { ErrorNotice, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

/** Sends a picture to the project, and gives its number to whoever wants to show it. */
export function PictureUpload(props: { label: string; onDone: (id: string) => void }) {
  const { id: project } = useProject()
  // Somebody who went on to another page writes there. What they left must not come back over it.
  const isOpen = useRef<boolean>(undefined)
  useEffect(() => {
    isOpen.current = true
    return () => {
      isOpen.current = false
    }
  }, [])
  const upload = useAction(
    (file: File) =>
      unwrap(
        api.POST('/api/studio/projects/{project}/pictures', {
          params: { path: { project } },
          // The generated types describe a file as text.
          body: { file } as unknown as { file: string },
          bodySerializer: () => {
            const form = new FormData()
            form.set('file', file)
            return form
          },
        }),
      ),
    {
      onDone: ({ id }) => {
        if (isOpen.current) props.onDone(id)
      },
    },
  )
  return (
    <>
      {upload.busy ? (
        <p role="status">{t('The picture is being uploaded.')}</p>
      ) : (
        <PicturePick icon="upload" label={props.label} onPick={upload.run} />
      )}
      <ErrorNotice error={upload.error} />
    </>
  )
}
