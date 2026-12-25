import { useQuery } from '@tanstack/react-query'

import { read } from '../data'
import { useProject } from '../ui/parts'

/** Places of the project whose import is finished, with the address of their newest version. */
export function usePlaces(): { id: string; name: string; url: string }[] {
  const project = useProject()
  const { data = [] } = useQuery(read.places(project.id))
  return data.flatMap(({ id, name, retired, versions }) => {
    const url = versions.findLast((version) => version.url)?.url
    return url && !retired ? [{ id, name, url }] : []
  })
}
