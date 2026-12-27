import { useQuery } from '@tanstack/react-query'

import { read } from '../data'
import { ErrorNotice, useProject } from '../ui/parts'
import { messageOf } from '../ui/useAction'
import { t } from '../words'

/** A picture of the project, or what became of it. Appears by itself once it was cleaned. */
export function StoredPicture({ id, alt }: { id: string; alt: string }) {
  const { data: picture, error } = useQuery(read.picture(useProject().id, id))
  if (error) return <ErrorNotice error={messageOf(error)} />
  if (picture?.state === 'unreadable') {
    return <ErrorNotice error={t('The picture could not be read. Choose a JPEG, PNG or WebP file.')} />
  }
  if (picture?.state !== 'ready') return <p role="status">{t('The picture is being prepared.')}</p>
  return <img className="stored-picture" src={picture.url} alt={alt} />
}
