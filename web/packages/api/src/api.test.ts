import { expect, it, vi } from 'vitest'

import { ApiError, createApi, textIn, unwrap } from '.'

it('[A3] falls back to the default language where a translation is missing', () => {
  expect(textIn({ de: 'Hallo', fr: 'Salut' }, 'fr', 'de')).toBe('Salut')
  expect(textIn({ de: 'Hallo', fr: '  ' }, 'fr', 'de')).toBe('Hallo')
  expect(textIn({ de: 'Hallo' }, 'fr', 'de')).toBe('Hallo')
  expect(textIn({}, 'fr', 'de')).toBe('')
})

function answerWith(status: number, body: unknown) {
  const fetch = vi.fn<(request: Request) => Promise<Response>>(() =>
    Promise.resolve(new Response(JSON.stringify(body), { status })),
  )
  vi.stubGlobal('fetch', fetch)
  return fetch
}

it('carries every problem the server names', async () => {
  const problems = [{ code: 'x', message: 'Wrong.', where: 'name' }]
  answerWith(422, { problems })
  const reply = unwrap(createApi('http://test').GET('/api/studio/projects'))
  await expect(reply).rejects.toMatchObject({ status: 422, problems, message: 'Wrong.', temporary: false })
})

it('tells a lost connection from a refusal', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.reject(new TypeError('offline'))),
  )
  const error: unknown = await unwrap(createApi('http://test').GET('/api/studio/projects')).catch(
    (caught: unknown) => caught,
  )
  expect(error).toBeInstanceOf(ApiError)
  expect(error).toMatchObject({ status: 0, temporary: true })
})

it('proves to the server that a change comes from our page', async () => {
  document.cookie = 'csrftoken=abc'
  const fetch = answerWith(200, { person: null })
  await unwrap(createApi('http://test').POST('/api/studio/logout'))
  expect(fetch.mock.calls[0]?.[0].headers.get('X-CSRFToken')).toBe('abc')
})
