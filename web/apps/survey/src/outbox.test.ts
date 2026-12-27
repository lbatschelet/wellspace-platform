import { ApiError, type NewSubmission } from '@wellspace/api'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { later } from '../../../tests/later'
import { type Attached, passing } from './files'
import { lasting } from './memory'
import { Outbox, type Post } from './outbox'

const body: NewSubmission = {
  visit: 'v',
  position: { e: 2_600_000, n: 1_200_000, h: 400 },
  floor: '',
  answers: [{ question: 'mood', state: 'answered', value: 80 }],
}
const offline = new ApiError(0, null)
const post = {
  send: vi.fn<Post['send']>(),
  sendFile: vi.fn<Post['sendFile']>(),
  withdraw: vi.fn<Post['withdraw']>(),
}
let store = passing()

const open = () => new Outbox(lasting('test:', localStorage), post, store)

beforeEach(() => {
  vi.useFakeTimers()
  localStorage.clear()
  store = passing()
  post.sendFile.mockReset().mockResolvedValue(undefined)
  post.send.mockReset().mockResolvedValue({ waits_for_approval: true })
  post.withdraw.mockReset().mockResolvedValue(undefined)
})
afterEach(() => vi.useRealTimers())

it('reports an answer as saved only once the server confirmed it', async () => {
  const outbox = open()
  const adding = outbox.add('a', body)
  expect(outbox.list()[0]).toMatchObject({ state: 'waiting', needsApproval: false })
  await expect(adding).resolves.toBe('saved')
  expect(outbox.list()[0]).toMatchObject({ state: 'saved', needsApproval: true })
})

it('[A15] keeps an answer that could not be sent and sends the same one again', async () => {
  post.send.mockRejectedValueOnce(offline).mockRejectedValueOnce(new ApiError(503, null))
  const outbox = open()
  await expect(outbox.add('a', body)).resolves.toBe('waiting')
  await vi.advanceTimersByTimeAsync(2_000)
  expect(outbox.unsent).toBe(true)
  await vi.advanceTimersByTimeAsync(5_000)
  expect(outbox.unsent).toBe(false)
  expect(post.send.mock.calls).toEqual([
    ['a', body],
    ['a', body],
    ['a', body],
  ])
})

it('[A15] still has the answer after the page was closed', async () => {
  post.send.mockRejectedValueOnce(offline)
  await open().add('a', body)
  const later = open()
  expect(later.unsent).toBe(true)
  await later.flush()
  expect(later.list()[0]?.state).toBe('saved')
})

it('does not keep trying what the server refuses', async () => {
  post.send.mockRejectedValue(new ApiError(422, { problems: [] }))
  const outbox = open()
  await expect(outbox.add('a', body)).resolves.toBe('refused')
  expect(outbox.list()[0]?.state).toBe('refused')
  await vi.advanceTimersByTimeAsync(600_000)
  expect(post.send).toHaveBeenCalledOnce()
})

it('takes an answer back only once the server has done so', async () => {
  const outbox = open()
  await outbox.add('b', body)
  await outbox.add('a', body)
  post.withdraw.mockRejectedValueOnce(offline)
  await expect(outbox.withdraw('a')).rejects.toBe(offline)
  expect(outbox.list()).toHaveLength(2)
  await outbox.withdraw('a')
  expect(outbox.list().map(({ id }) => id)).toEqual(['b'])
})

it('[A15] forgets no answer that another tab has written down', async () => {
  const [first, second] = [open(), open()]
  post.send.mockRejectedValue(offline)
  await first.add('a', body)
  await second.add('b', body)
  post.send.mockResolvedValue({ waits_for_approval: false })
  await first.flush()
  const found = open()
    .list()
    .map(({ id, state }) => [id, state])
  expect(found).toEqual([
    ['a', 'saved'],
    ['b', 'waiting'],
  ])
})

it('[A15] sends an answer once, however often it is asked to', async () => {
  const outbox = open()
  const adding = outbox.add('a', body)
  await Promise.all([outbox.flush(), outbox.flush(), adding])
  await outbox.flush()
  expect(post.send).toHaveBeenCalledOnce()
})

it('[A15] tries again for all answers together, not for each one', async () => {
  post.send.mockRejectedValue(offline)
  const outbox = open()
  await outbox.add('a', body)
  await outbox.add('b', body)
  await vi.advanceTimersByTimeAsync(4_900)
  expect(post.send).toHaveBeenCalledTimes(2)
  await vi.advanceTimersByTimeAsync(100)
  expect(post.send).toHaveBeenCalledTimes(4)
})

it('[A15] tries again every minute in the end', async () => {
  post.send.mockRejectedValue(offline)
  void open().add('a', body)
  await vi.advanceTimersByTimeAsync((2 + 5 + 15 + 30) * 1000)
  expect(post.send).toHaveBeenCalledTimes(5)
  await vi.advanceTimersByTimeAsync(120_000)
  expect(post.send).toHaveBeenCalledTimes(7)
})

it('[U4] takes back an answer that is still on its way', async () => {
  const sending = later<{ waits_for_approval: boolean }>()
  post.send.mockReturnValueOnce(sending.promise)
  const outbox = open()
  void outbox.add('a', body)
  const back = outbox.withdraw('a')
  await vi.advanceTimersByTimeAsync(0)
  expect(post.withdraw).not.toHaveBeenCalled()
  sending.resolve({ waits_for_approval: false })
  await back
  expect(post.withdraw).toHaveBeenCalledWith('a', 'v')
  expect(outbox.list()).toEqual([])
})

it('[U4] takes back an answer that never arrived, and ignores one it does not know', async () => {
  post.withdraw.mockRejectedValue(new ApiError(404, null))
  const outbox = open()
  await outbox.add('a', body)
  await outbox.withdraw('unknown')
  await outbox.withdraw('a')
  expect(post.withdraw).toHaveBeenCalledOnce()
  expect(outbox.list()).toEqual([])
})

it.each(['"text"', '[null, {}, {"id": "a"}]', '{broken'])('starts empty if it finds %s', (written) => {
  localStorage.setItem('test:sent', written)
  expect(open().list()).toEqual([])
})

it('tells listeners about changes until they leave', async () => {
  const listener = vi.fn()
  const outbox = open()
  const leave = outbox.subscribe(listener)
  await outbox.add('a', body)
  expect(listener).toHaveBeenCalledTimes(2)
  leave()
  await outbox.withdraw('a')
  expect(listener).toHaveBeenCalledTimes(2)
})

const content = new Blob(['photo'])
const file: Attached = { question: 'view', number: 'n1', content, without: { photo: null, lost: true } }
const withPhoto: NewSubmission = {
  ...body,
  answers: [...body.answers, { question: 'view', state: 'answered', value: { photo: 'n1', lost: false } }],
}
const lost: NewSubmission = {
  ...body,
  answers: [...body.answers, { question: 'view', state: 'answered', value: file.without }],
}

it('sends a photo before the answer that names it, and then forgets it', async () => {
  const order: string[] = []
  post.sendFile.mockImplementation(() => Promise.resolve(order.push('file')))
  post.send.mockImplementation(() => {
    order.push('answer')
    return Promise.resolve({ waits_for_approval: false })
  })
  await expect(open().add('a', withPhoto, [file])).resolves.toBe('saved')
  expect(order).toEqual(['file', 'answer'])
  expect(post.sendFile).toHaveBeenCalledWith('v', { question: 'view', number: 'n1', content })
  expect(post.send).toHaveBeenCalledWith('a', withPhoto)
  await expect(store.get('n1')).resolves.toBeNull()
})

it('[A15] keeps a photo that could not be sent, also after the page was closed', async () => {
  post.sendFile.mockRejectedValueOnce(offline)
  await expect(open().add('a', withPhoto, [file])).resolves.toBe('waiting')
  expect(post.send).not.toHaveBeenCalled()
  await open().flush()
  expect(post.sendFile).toHaveBeenCalledTimes(2)
  expect(post.send).toHaveBeenCalledWith('a', withPhoto)
})

it('[K12] sends the answer without its photo if the server has no room for it', async () => {
  post.sendFile.mockRejectedValue(new ApiError(422, { problems: [] }))
  await expect(open().add('a', withPhoto, [file])).resolves.toBe('saved')
  expect(post.send).toHaveBeenCalledWith('a', lost)
})

it('[A15] sends the answer also if the browser has deleted its photo', async () => {
  post.sendFile.mockRejectedValueOnce(offline)
  await open().add('a', withPhoto, [file])
  store = passing()
  await open().flush()
  expect(post.send).toHaveBeenCalledWith('a', lost)
})

it('forgets the photo of an answer that is refused or taken back', async () => {
  post.send.mockRejectedValueOnce(new ApiError(422, { problems: [] }))
  await open().add('a', withPhoto, [file])
  await expect(store.get('n1')).resolves.toBeNull()
  post.sendFile.mockRejectedValue(offline)
  const outbox = open()
  await outbox.add('b', withPhoto, [file])
  await expect(store.get('n1')).resolves.toBe(content)
  await outbox.withdraw('b')
  await expect(store.get('n1')).resolves.toBeNull()
})
