import type { GivenAnswer, Survey, Visit } from '@wellspace/api'

import type { Memory } from './memory'

const nameOf = (visit: string) => `about-${visit}`

/** What somebody said about themselves is asked once, and sent again with every further spot of the visit. */
export function rememberPerson(memory: Memory, survey: Survey, visit: string, answers: GivenAnswer[]): void {
  const about = new Set(survey.questions.filter((entry) => entry.about_person).map((entry) => entry.key))
  memory.write(
    nameOf(visit),
    answers.filter((answer) => about.has(answer.question)),
  )
}

export function rememberedPerson(memory: Memory, visit: Visit): GivenAnswer[] {
  return (memory.read(nameOf(visit.id)) ?? []) as GivenAnswer[]
}

export function forgetPerson(memory: Memory, visit: string): void {
  memory.write(nameOf(visit), [])
}
