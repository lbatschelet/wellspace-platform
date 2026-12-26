import { expect, it, vi } from 'vitest'

import { fetchCounting } from './counting'

it('tells about every part of a file and hands the file on unchanged', async () => {
  const parts = [new Uint8Array([1, 2]), new Uint8Array([3])]
  const body = new ReadableStream({
    start(stream) {
      for (const part of parts) stream.enqueue(part)
      stream.close()
    },
  })
  const fetching = vi.fn(() => Promise.resolve(new Response(body, { headers: { 'X-Kind': 'model' } })))
  vi.stubGlobal('fetch', fetching)
  const onBytes = vi.fn()
  const options = { cache: 'no-store' } as const
  const response = await fetchCounting('/first.glb', options, onBytes)
  expect(new Uint8Array(await response.arrayBuffer())).toEqual(new Uint8Array([1, 2, 3]))
  expect(onBytes.mock.calls).toEqual([[2], [1]])
  expect(response.headers.get('X-Kind')).toBe('model')
  expect(fetching).toHaveBeenCalledExactlyOnceWith('/first.glb', options)
})

it('passes on that a file is missing', async () => {
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(null, { status: 404 })))
  const response = await fetchCounting('/first.glb', {}, vi.fn())
  expect(response.status).toBe(404)
})
