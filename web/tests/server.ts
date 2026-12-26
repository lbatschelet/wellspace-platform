import { vi } from 'vitest'

/** A server that only says what it is told to. */

export interface Asked {
  method: string
  path: string
  query: Record<string, string>
  /** What was sent as JSON, or else as text. */
  body: unknown
}

/** An answer, a status, a whole response, or null for no connection. */
export type Reply = ((asked: Asked) => unknown) | number | Response | null

/**
 * Answers every request in place of the server. `replies` maps "METHOD end-of-path" to what it says; a name
 * without a reply is not found. What was asked is written down in the list it gives back. With `only`, it is
 * the server of that address: an app of an earlier test may still try to send, and finds no connection.
 */
export function serve(replies: Record<string, Reply>, only?: string): Asked[] {
  const asked: Asked[] = []
  vi.stubGlobal('fetch', async (question: Request | string) => {
    const request = new Request(question)
    if (only && new URL(request.url).origin !== only) throw new TypeError('no connection')
    const one = await read(request)
    asked.push(one)
    const found = Object.entries(replies).find(([key]) => {
      const [method, end = ''] = key.split(' ')
      return method === request.method && new RegExp(`${end}$`).test(one.path)
    })
    const reply = found ? found[1] : 404
    if (reply === null) throw new TypeError('no connection')
    if (reply instanceof Response) return reply
    if (typeof reply === 'number') return new Response('{}', { status: reply })
    const said = await reply(one)
    return said instanceof Response ? said : new Response(JSON.stringify(said), { status: 200 })
  })
  return asked
}

/** Vitest cannot send the simulated browser's files, so forms are those of Node. */
export async function sendForms(): Promise<void> {
  const form = await new Response(new URLSearchParams()).formData()
  vi.stubGlobal('FormData', form.constructor)
}

async function read(request: Request): Promise<Asked> {
  const { pathname: path, searchParams } = new URL(request.url)
  const text = await request.text()
  const isJson = request.headers.get('Content-Type') === 'application/json'
  const body = isJson ? (JSON.parse(text) as unknown) : text
  return { method: request.method, path, query: Object.fromEntries(searchParams), body }
}
