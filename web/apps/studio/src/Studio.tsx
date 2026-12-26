import { ApiError } from '@wellspace/api'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import { RouterProvider } from 'react-router/dom'

import { createRouter } from './router'

export interface StudioProps {
  /** How often something is read again after the server could not be reached. */
  retries?: number
}

/** The whole studio, at the address the browser shows. */
export function Studio({ retries = 2 }: StudioProps) {
  const [router] = useState(createRouter)
  const [queries] = useState(() => {
    const retry = (count: number, error: Error) =>
      count < retries && error instanceof ApiError && error.temporary
    return new QueryClient({ defaultOptions: { queries: { staleTime: 10_000, retry } } })
  })
  return (
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
