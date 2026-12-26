import { ApiError, type NewSubmission } from '@wellspace/api'

import type { Memory } from './memory'

export type SendState = 'waiting' | 'saved' | 'refused'

/** One of this person's answers, on its way or arrived. */
export interface Sent {
  id: string
  state: SendState
  body: NewSubmission
  needsApproval: boolean
}

export interface Post {
  send: (id: string, body: NewSubmission) => Promise<{ waits_for_approval: boolean }>
  withdraw: (id: string, visit: string) => Promise<unknown>
}

/** How long to wait before trying again, and from then on. */
const PAUSES_S = [2, 5, 15, 30]
const LONGEST_PAUSE_S = 60

const isSent = (item: Partial<Sent> | null): item is Sent => Boolean(item?.id && item.body)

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

  async add(id: string, body: NewSubmission): Promise<SendState> {
    this.change((items) => [...items, { id, body, state: 'waiting', needsApproval: false }])
    return this.attempt({ id, body })
  }

  /** Tries everything that has not arrived. Called at the start and when the connection returns. */
  async flush(): Promise<void> {
    clearTimeout(this.timer)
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
  }

  private attempt({ id, body }: Pick<Sent, 'id' | 'body'>): Promise<SendState> {
    const running = this.sending.get(id)
    if (running) return running
    const attempt = this.send(id, body).finally(() => this.sending.delete(id))
    this.sending.set(id, attempt)
    return attempt
  }

  private async send(id: string, body: NewSubmission): Promise<SendState> {
    try {
      const reply = await this.post.send(id, body)
      this.failures = 0
      this.update(id, { state: 'saved', needsApproval: reply.waits_for_approval })
      return 'saved'
    } catch (error) {
      if (error instanceof ApiError && !error.temporary) {
        this.update(id, { state: 'refused' })
        return 'refused'
      }
      this.tryLater()
      return 'waiting'
    }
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
