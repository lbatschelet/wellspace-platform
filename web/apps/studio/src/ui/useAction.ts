import { ApiError } from '@wellspace/api'
import { type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query'

export function messageOf(error: unknown): string {
  if (error instanceof ApiError && error.status === 0)
    return 'The server cannot be reached. Check your connection.'
  return error instanceof Error ? error.message : 'Something went wrong.'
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
    busy: mutation.isPending,
    done: mutation.isSuccess,
    error: mutation.error ? messageOf(mutation.error) : null,
  }
}
