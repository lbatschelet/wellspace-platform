import type { GivenAnswer, Survey, Visit } from '@wellspace/api'
import type { Position } from '@wellspace/viewer'
import { useState } from 'react'

import { forgetPerson, rememberedPerson, rememberPerson } from './aboutPerson'
import type { Address } from './address'
import type { Attached } from './files'
import type { Services } from './services'
import type { Outbox, Sent } from './outbox'
import { needsConsent, rememberedVisit, rememberVisit, startVisit } from './survey'
import type { Words } from './words'

/** What the person is doing right now. */
export type Mode =
  | { kind: 'looking' | 'choosing' | 'info' | 'done' }
  /** The spot can still be moved. */
  | { kind: 'confirming'; position: Position }
  | { kind: 'consent'; position: Position }
  | { kind: 'answering'; position: Position; visit: Visit; known: GivenAnswer[] }
  | { kind: 'reading'; id: string }

export interface AnsweringOptions {
  address: Address
  services: Services
  survey: Survey
  outbox: Outbox
  language: string
  words: Words
}

/** The way from a spot on the map to a sent answer. */
export function useAnswering({ address, services, survey, outbox, language, words }: AnsweringOptions) {
  const { api, device, session } = services
  // The info opens on the first visit, and again after its text has changed.
  const info = survey.info[survey.default_language] ?? ''
  const [mode, setMode] = useState<Mode>(() => ({ kind: device.read('info') === info ? 'looking' : 'info' }))
  const [status, setStatus] = useState<string | null>(null)

  const look = (message: string | null = null) => {
    setMode({ kind: 'looking' })
    setStatus(message)
  }
  const answer = (position: Position, visit: Visit) => {
    rememberVisit(session, { visit, station: address.station })
    setMode({ kind: 'answering', position, visit, known: rememberedPerson(session, visit) })
  }
  const begin = async (position: Position, consent: boolean) => {
    try {
      answer(position, await startVisit(api, address, { language, consent }))
    } catch {
      look(words.failed)
    }
  }

  return {
    mode,
    status,
    look,
    begin,
    say: setStatus,
    open: (next: Mode) => {
      setStatus(null)
      setMode(next)
    },
    closeInfo: () => {
      device.write('info', info)
      look()
    },
    choose: (position: Position) => {
      setStatus(null)
      setMode({ kind: 'confirming', position })
    },
    confirm: (position: Position) => {
      const visit = rememberedVisit(session, survey, address.station)
      if (visit) answer(position, visit)
      else if (needsConsent(survey)) setMode({ kind: 'consent', position })
      else void begin(position, false)
    },
    send: async (position: Position, visit: Visit, answers: GivenAnswer[], files: Attached[]) => {
      look(words.saving)
      rememberPerson(session, survey, visit.id, answers)
      const state = await outbox.add(crypto.randomUUID(), { visit: visit.id, position, answers }, files)
      const waits = survey.others_shown && survey.others_need_approval
      const saved = waits ? words.savedWaiting : words.saved
      setStatus({ saved, waiting: words.unsent, refused: words.refused }[state])
      // Whoever is already busy with the next spot is not interrupted.
      if (state !== 'refused') setMode((current) => (current.kind === 'looking' ? { kind: 'done' } : current))
      // Perhaps because of what was said about the person: then it has to be asked again.
      else forgetPerson(session, visit.id)
    },
    takeBack: async ({ id, body: { visit } }: Sent) => {
      await outbox.withdraw(id)
      // With the last answer of a visit goes what was said about the person.
      if (!outbox.list().some((item) => item.body.visit === visit)) forgetPerson(session, visit)
      look(words.takenBack)
    },
  }
}

export type Answering = ReturnType<typeof useAnswering>
