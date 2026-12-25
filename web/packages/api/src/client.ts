import createClient, { type Client } from 'openapi-fetch'

import type { paths } from './schema'
import type { Problem } from './types'

export type Api = Client<paths>

/** The server said no. `problems` holds everything that is wrong. Status 0: the server could not be reached. */
export class ApiError extends Error {
  readonly status: number
  readonly problems: Problem[]
  readonly body: unknown

  constructor(status: number, body: unknown) {
    const problems = readProblems(body)
    super(problems.map((problem) => problem.message).join(' ') || `Error ${status}`)
    this.status = status
    this.problems = problems
    this.body = body
  }

  /** Worth trying again later without changing anything. */
  get temporary(): boolean {
    return this.status === 0 || this.status === 429 || this.status >= 500
  }
}

function readProblems(body: unknown): Problem[] {
  const problems = (body as { problems?: unknown } | null)?.problems
  return Array.isArray(problems) ? (problems as Problem[]) : []
}

function cookie(name: string): string {
  const entry = document.cookie.split('; ').find((part) => part.startsWith(`${name}=`))
  return entry?.slice(name.length + 1) ?? ''
}

export function createApi(baseUrl = window.location.origin): Api {
  const api = createClient<paths>({ baseUrl, fetch: (request) => fetch(request) })
  api.use({
    onRequest({ request }) {
      if (request.method !== 'GET') request.headers.set('X-CSRFToken', cookie('csrftoken'))
      return request
    },
  })
  return api
}

interface Reply<Data> {
  data?: Data
  error?: unknown
  response: Response
}

/** The content of a reply. Throws `ApiError` for every other outcome, also without a connection. */
export async function unwrap<Data>(reply: Promise<Reply<Data>>): Promise<Data> {
  const { data, error, response } = await reply.catch(() => {
    throw new ApiError(0, null)
  })
  if (!response.ok) throw new ApiError(response.status, error)
  return data as Data
}
