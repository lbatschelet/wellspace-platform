import { ApiError } from '@wellspace/api'
import { type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query'

import { explain, t } from '../words'

export function messageOf(error: unknown): string {
  if (!(error instanceof ApiError)) return error instanceof Error ? error.message : t('Something went wrong.')
  if (error.status === 0) return t('The server cannot be reached. Check your connection.')
  return error.problems.map(explain).join(' ') || t('Something went wrong.')
}

/** Something that changes data on the server. Afterwards everything under `refresh` is read again. */
export function useAction<Input, Output>(
  action: (input: Input) => Promise<Output>,
  options: { refresh?: QueryKey; onDone?: (output: Output) => void } = {},
) {
  const queries = useQueryClient()
  const mutation = useMutation({
    mutationFn: action,
    onSuccess: async (output) => {
      options.onDone?.(output)
      if (options.refresh) await queries.invalidateQueries({ queryKey: options.refresh })
    },
  })
  return {
    run: (input: Input) => {
      mutation.mutate(input)
    },
    /** The same, and says whether it worked. What went wrong is in `error`. */
    attempt: (input: Input): Promise<boolean> =>
      mutation.mutateAsync(input).then(
        () => true,
        () => false,
      ),
    busy: mutation.isPending,
    done: mutation.isSuccess,
    error: mutation.error ? messageOf(mutation.error) : null,
  }
}
