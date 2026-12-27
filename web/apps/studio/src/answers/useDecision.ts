import { unwrap } from '@wellspace/api'

import { api } from '../data'
import { useAction } from '../ui/useAction'

export const SUBMISSIONS = '/api/studio/projects/{project}/surveys/{survey}/submissions'

export interface Decision {
  submissions: string[]
  approval: 'approved' | 'rejected'
}

/** Lets other participants see answers, or keeps them from it. */
export function useDecision(project: string, survey: string, onDone: (decided: number) => void) {
  return useAction(
    async ({ submissions, approval }: Decision) => {
      const params = { path: { project, survey } }
      await unwrap(api.POST(`${SUBMISSIONS}/approval`, { params, body: { submissions, approval } }))
      return submissions.length
    },
    { refresh: ['project', project], onDone },
  )
}
