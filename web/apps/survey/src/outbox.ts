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

const PAUSES_S = [2, 5, 15, 30, 60]

/**
 * Keeps answers until the server has confirmed them. An answer is written down before the first attempt, and
 * its number stays the same, so that trying again can never save it twice.
 */
export class Outbox {
  private items: readonly Sent[]
  private readonly listeners = new Set<() => void>()
  private readonly sending = new Set<string>()
  private timer: ReturnType<typeof setTimeout> | undefined
  private failures = 0

  constructor(
    private readonly memory: Memory,
    private readonly post: Post,
  ) {
    this.items = (memory.read('sent') as Sent[] | null) ?? []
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
    this.change([...this.items, { id, body, state: 'waiting', needsApproval: false }])
    await this.attempt(id)
    return this.items.find((item) => item.id === id)?.state ?? 'waiting'
  }

  /** Tries everything that has not arrived. Called at the start and when the connection returns. */
  async flush(): Promise<void> {
    clearTimeout(this.timer)
    const waiting = this.items.filter((item) => item.state === 'waiting')
    await Promise.all(waiting.map((item) => this.attempt(item.id)))
  }

  /** Takes an answer back, on the server too. Rejects if the server cannot be reached. */
  async withdraw(id: string): Promise<void> {
    const item = this.items.find((entry) => entry.id === id)
    if (!item) return
    await this.post.withdraw(id, item.body.visit).catch((error: unknown) => {
      // Never arrived: then there is nothing to take back.
      if (!(error instanceof ApiError && error.status === 404)) throw error
    })
    this.change(this.items.filter((entry) => entry.id !== id))
  }

  private async attempt(id: string): Promise<void> {
    const item = this.items.find((entry) => entry.id === id)
    if (!item || this.sending.has(id)) return
    this.sending.add(id)
    try {
      const reply = await this.post.send(id, item.body)
      this.failures = 0
      this.update(id, { state: 'saved', needsApproval: reply.waits_for_approval })
    } catch (error) {
      if (error instanceof ApiError && !error.temporary) this.update(id, { state: 'refused' })
      else this.tryLater()
    } finally {
      this.sending.delete(id)
    }
  }

  private tryLater(): void {
    const pause = PAUSES_S[Math.min(this.failures++, PAUSES_S.length - 1)] ?? 60
    clearTimeout(this.timer)
    this.timer = setTimeout(() => void this.flush(), pause * 1000)
  }

  private update(id: string, changes: Partial<Sent>): void {
    this.change(this.items.map((item) => (item.id === id ? { ...item, ...changes } : item)))
  }

  private change(items: readonly Sent[]): void {
    this.items = items
    this.memory.write('sent', items)
    for (const listener of this.listeners) listener()
  }
}
