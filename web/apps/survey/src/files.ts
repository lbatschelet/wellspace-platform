import type { Attachment } from '@wellspace/questions'

/** A file together with the question it answers. */
export interface Attached extends Attachment {
  question: string
}

/** Keeps files until the server has them. They are too large for the memory that keeps the answers. */
export interface FileStore {
  put(number: string, content: Blob): Promise<void>
  get(number: string): Promise<Blob | null>
  remove(numbers: readonly string[]): Promise<void>
}

/** Forgets everything with the page. */
export function passing(): FileStore {
  const files = new Map<string, Blob>()
  return {
    put: (number, content) => Promise.resolve(void files.set(number, content)),
    get: (number) => Promise.resolve(files.get(number) ?? null),
    remove: (numbers) => {
      for (const number of numbers) files.delete(number)
      return Promise.resolve()
    },
  }
}

const TABLE = 'files'

function settled<Value>(request: IDBRequest<Value>): Promise<Value> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => {
      resolve(request.result)
    }
    request.onerror = () => {
      reject(new Error('The browser refused', { cause: request.error }))
    }
  })
}

/** For people's own devices. Falls back to forgetting where the browser forbids storing. */
export function kept(name: string, browser: () => IDBFactory = () => window.indexedDB): FileStore {
  const fallback = passing()
  const work = async <Value>(run: (files: IDBObjectStore) => IDBRequest<Value>): Promise<Value> => {
    const opening = browser().open(name, 1)
    opening.onupgradeneeded = () => {
      opening.result.createObjectStore(TABLE)
    }
    const database = await settled(opening)
    try {
      return await settled(run(database.transaction(TABLE, 'readwrite').objectStore(TABLE)))
    } finally {
      database.close()
    }
  }
  return {
    async put(number, content) {
      await fallback.put(number, content)
      // Its bytes and not the file itself, which some iPhones cannot store.
      const bytes = await content.arrayBuffer()
      await work((files) => files.put(bytes, number)).catch(() => undefined)
    },
    async get(number) {
      const here = await fallback.get(number)
      if (here) return here
      const bytes: unknown = await work<unknown>((files) => files.get(number)).catch(() => undefined)
      return bytes === undefined ? null : new Blob([bytes as ArrayBuffer], { type: 'image/jpeg' })
    },
    async remove(numbers) {
      await fallback.remove(numbers)
      for (const number of numbers) await work((files) => files.delete(number)).catch(() => undefined)
    },
  }
}
