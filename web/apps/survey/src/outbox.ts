import { ApiError, type NewSubmission } from '@wellspace/api'

import type { Attached, FileStore } from './files'
import type { Memory } from './memory'

export type SendState = 'waiting' | 'saved' | 'refused'

/** One of this person's answers, on its way or arrived. */
export interface Sent {
  id: string
  state: SendState
  body: NewSubmission
  needsApproval: boolean
  /** To be sent before the answer. Their content lies in the file store. */
  files?: readonly Waiting[]
}

type Waiting = Omit<Attached, 'content'>

export interface Post {
  send: (id: string, body: NewSubmission) => Promise<{ waits_for_approval: boolean }>
  sendFile: (visit: string, file: Omit<Attached, 'without'>) => Promise<unknown>
  withdraw: (id: string, visit: string) => Promise<unknown>
}

type Letter = Pick<Sent, 'id' | 'body' | 'files'>

/** How long to wait before trying again, and from then on. */
const PAUSES_S = [2, 5, 15, 30]
const LONGEST_PAUSE_S = 60

const isSent = (item: Partial<Sent> | null): item is Sent => Boolean(item?.id && item.body)

function withoutFile(body: NewSubmission, { question, without }: Waiting): NewSubmission {
  const answers = body.answers.map((answer) =>
    answer.question === question ? { ...answer, value: without } : answer,
  )
  return { ...body, answers }
}

/** What is written down may come from an older version of the app, or be damaged. */
function writtenDown(memory: Memory): readonly Sent[] {
  const items = memory.read('sent')
  return Array.isArray(items) ? (items as (Partial<Sent> | null)[]).filter(isSent) : []
}

/**
 * Keeps answers until the server has confirmed them. An answer is written down before the first attempt, and
 * its number stays the same, so that trying again can never save it twice. Several tabs may share one memory:
 * every change is made to what is written down now, so that no tab forgets the answers of another.
 */
export class Outbox {
  private items: readonly Sent[]
  private readonly listeners = new Set<() => void>()
  private readonly sending = new Map<string, Promise<SendState>>()
  private timer: ReturnType<typeof setTimeout> | undefined
  private failures = 0

  constructor(
    private readonly memory: Memory,
    private readonly post: Post,
    private readonly store: FileStore,
  ) {
    this.items = writtenDown(memory)
  }

  readonly list = (): readonly Sent[] => this.items

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  get unsent(): boolean {
    return this.items.some((item) => item.state === 'waiting')
  }

  async add(id: string, body: NewSubmission, attached: readonly Attached[] = []): Promise<SendState> {
    const files = attached.map(({ number, question, without }) => ({ number, question, without }))
    this.change((items) => [...items, { id, body, files, state: 'waiting', needsApproval: false }])
    const stored = Promise.all(attached.map(({ number, content }) => this.store.put(number, content)))
    return this.attempt({ id, body, files }, stored)
  }

  /** Tries everything that has not arrived. Called at the start and when the connection returns. */
  async flush(): Promise<void> {
    const waiting = this.items.filter((item) => item.state === 'waiting')
    await Promise.all(waiting.map((item) => this.attempt(item)))
  }

  /** Takes an answer back, on the server too. Rejects if the server cannot be reached. */
  async withdraw(id: string): Promise<void> {
    const item = this.items.find((entry) => entry.id === id)
    if (!item) return
    // Otherwise the answer could arrive after the server said that it knows of none.
    await this.sending.get(id)
    await this.post.withdraw(id, item.body.visit).catch((error: unknown) => {
      // Never arrived: then there is nothing to take back.
      if (!(error instanceof ApiError && error.status === 404)) throw error
    })
    this.change((items) => items.filter((entry) => entry.id !== id))
    await this.forget(item)
  }

  private attempt(item: Letter, stored?: Promise<unknown>): Promise<SendState> {
    const { id } = item
    const running = this.sending.get(id)
    if (running) return running
    const attempt = this.send(item, stored).finally(() => this.sending.delete(id))
    this.sending.set(id, attempt)
    return attempt
  }

  private async send(item: Letter, stored?: Promise<unknown>): Promise<SendState> {
    const { id } = item
    try {
      await stored
      const reply = await this.post.send(id, await this.sendFiles(item))
      this.failures = 0
      this.update(id, { state: 'saved', needsApproval: reply.waits_for_approval })
      await this.forget(item)
      return 'saved'
    } catch (error) {
      if (error instanceof ApiError && !error.temporary) {
        this.update(id, { state: 'refused' })
        await this.forget(item)
        return 'refused'
      }
      this.tryLater()
      return 'waiting'
    }
  }

  /** The answer as it can be sent: without the files that are gone or that the server does not take. */
  private async sendFiles({ body, files = [] }: Letter): Promise<NewSubmission> {
    let sent = body
    for (const file of files) {
      const content = await this.store.get(file.number)
      const arrived = content !== null && (await this.sendFile(body.visit, { ...file, content }))
      if (!arrived) sent = withoutFile(sent, file)
    }
    return sent
  }

  private async sendFile(visit: string, { number, question, content }: Attached): Promise<boolean> {
    try {
      await this.post.sendFile(visit, { number, question, content })
      return true
    } catch (error) {
      if (error instanceof ApiError && !error.temporary) return false
      throw error
    }
  }

  private async forget({ files = [] }: Letter): Promise<void> {
    await this.store.remove(files.map(({ number }) => number))
  }

  private tryLater(): void {
    const pause = PAUSES_S[this.failures++] ?? LONGEST_PAUSE_S
    clearTimeout(this.timer)
    this.timer = setTimeout(() => void this.flush(), pause * 1000)
  }

  private update(id: string, changes: Partial<Sent>): void {
    this.change((items) => items.map((item) => (item.id === id ? { ...item, ...changes } : item)))
  }

  private change(edit: (items: readonly Sent[]) => readonly Sent[]): void {
    this.items = edit(writtenDown(this.memory))
    this.memory.write('sent', this.items)
    for (const listener of this.listeners) listener()
  }
}
