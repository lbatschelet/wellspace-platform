import { IDBFactory } from 'fake-indexeddb'
import { expect, it, vi } from 'vitest'

import { kept, passing } from './files'

const PHOTO = new Blob(['photo'], { type: 'image/jpeg' })

const text = async (file: Blob | null) => (file ? await file.text() : null)

it.each([
  ['only here', () => passing()],
  ['in the browser', () => kept('test', () => browser)],
])('keeps files %s until they are removed', async (_, open) => {
  const store = open()
  await store.put('a', PHOTO)
  await store.put('b', new Blob(['other']))
  expect(await text(await store.get('a'))).toBe('photo')
  await store.remove(['a'])
  expect(await store.get('a')).toBeNull()
  expect(await text(await store.get('b'))).toBe('other')
})

const browser = new IDBFactory()

it('[A15] still has a file after the page was closed', async () => {
  const shared = new IDBFactory()
  await kept('test', () => shared).put('a', PHOTO)
  const found = await kept('test', () => shared).get('a')
  expect(await text(found)).toBe('photo')
  expect(found?.type).toBe('image/jpeg')
  await kept('test', () => shared).remove(['a'])
  expect(await kept('test', () => shared).get('a')).toBeNull()
})

it('uses the store of the browser', async () => {
  vi.stubGlobal('indexedDB', new IDBFactory())
  await kept('test').put('a', PHOTO)
  expect(await text(await kept('test').get('a'))).toBe('photo')
  vi.unstubAllGlobals()
})

it('lets a newer app change the store, in another tab too', async () => {
  const shared = new IDBFactory()
  await kept('test', () => shared).put('a', PHOTO)
  await new Promise((resolve, reject) => {
    const newer = shared.open('test', 2)
    newer.onsuccess = resolve
    newer.onblocked = reject
  })
})

it('keeps the files of every survey apart', async () => {
  const shared = new IDBFactory()
  await kept('one', () => shared).put('a', PHOTO)
  expect(await kept('two', () => shared).get('a')).toBeNull()
})

it('keeps files until the page closes where a newer app has changed the store', async () => {
  const shared = new IDBFactory()
  await new Promise((resolve) => {
    shared.open('test', 2).onsuccess = resolve
  })
  const store = kept('test', () => shared)
  await store.put('a', PHOTO)
  expect(await store.get('a')).toBe(PHOTO)
  expect(await kept('test', () => shared).get('a')).toBeNull()
})

it('keeps files until the page closes where the browser forbids storing', async () => {
  const forbidden = () => {
    throw new Error('not in a private window')
  }
  const store = kept('test', forbidden)
  await store.put('a', PHOTO)
  expect(await store.get('a')).toBe(PHOTO)
  expect(await store.get('unknown')).toBeNull()
  await store.remove(['a'])
  expect(await store.get('a')).toBeNull()
})
