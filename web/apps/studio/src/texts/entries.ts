import type { AppText } from '@wellspace/api'

/** What somebody wrote and did not save yet, by text and language. */
export type Changes = Readonly<Record<string, Change>>

export interface Change {
  key: string
  language: string
  /** What stood there when they began to write. */
  before: string
  text: string
}

export function written(entry: AppText, language: string, changes: Changes): string {
  return changes[`${entry.key}.${language}`]?.text ?? entry.own[language] ?? ''
}

/** A text that is back to what is saved is no change any more. */
export function withChange(changes: Changes, entry: AppText, language: string, text: string): Changes {
  const id = `${entry.key}.${language}`
  const before = changes[id]?.before ?? entry.own[language] ?? ''
  const others = Object.fromEntries(Object.entries(changes).filter(([other]) => other !== id))
  return text === before ? others : { ...others, [id]: { key: entry.key, language, before, text } }
}

/** Keeps what was written while `sent` was being saved. It now builds on what was saved. */
export function withoutSent(changes: Changes, sent: Changes): Changes {
  const later = Object.entries(changes).filter(([id, change]) => change.text !== sent[id]?.text)
  return Object.fromEntries(
    later.map(([id, change]) => [id, { ...change, before: sent[id]?.text.trim() ?? change.before }]),
  )
}

/** Nobody has translated it yet, so a survey in this language cannot be published. */
export function isMissing(entry: AppText, language: string): boolean {
  return !entry.own[language] && !entry.usual[language]
}

/** The spots where the app puts in a number, such as {n}. */
export function gaps(entry: AppText): string {
  return (entry.usual.en?.match(/\{\w+\}/g) ?? []).join(' ')
}
