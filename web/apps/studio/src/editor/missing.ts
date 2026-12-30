import type { Problem, SurveyDocument, Text } from '@wellspace/api'

import { nameOf } from './document'
import { t } from '../words'

export type SectionName = 'texts' | 'questions' | 'stations' | 'settings'

/** Where in the editor something is missing. */
export interface Spot {
  section: SectionName
  /** The question to open. */
  question: string | null
  /** The questionnaire to choose. */
  questionnaire: string | null
  /** The language in which a text is missing. */
  language: string | null
}

export interface Gap {
  name: string
  problems: Problem[]
  /** Null if it cannot be filled in this editor. */
  spot: Spot | null
}

/** The first part of `where`, as the server names it, and where a person finds it. */
const PARTS: Partial<Record<string, { section: SectionName; name: string }>> = {
  title: { section: 'texts', name: t('Title') },
  info: { section: 'texts', name: t('Information') },
  consent: { section: 'texts', name: t('Consent, optional') },
  logos: { section: 'texts', name: t('Logos') },
  default_language: { section: 'texts', name: t('Default language') },
  questions: { section: 'questions', name: t('Questions') },
  questionnaires: { section: 'questions', name: t('Questionnaires') },
  default_questionnaire: { section: 'questions', name: t('Questionnaires') },
  stations: { section: 'stations', name: t('Stations') },
  floors: { section: 'settings', name: t('Floors') },
  place: { section: 'settings', name: t('Place') },
  marker_question: { section: 'settings', name: t('Colour of the markers') },
  others_answers: { section: 'settings', name: t('Answers of other people') },
}

/** The part of the survey, and the key of the question, questionnaire or station in it. */
function startOf(where: string): [part: string, key: string] {
  const [part = '', key = ''] = where.split('.')
  return [part, key]
}

/** What a question, a questionnaire, a station or a floor is called. Null for everything else. */
function ownName(survey: SurveyDocument, part: string, key: string): string | null {
  const { questions, questionnaires, stations, floors } = survey
  const names: Partial<Record<string, { key: string; name: Text | string }[]>> = {
    questions: questions.map((entry) => ({ key: entry.key, name: entry.label })),
    ...{ questionnaires, stations, floors },
  }
  const name = names[part]?.find((entry) => entry.key === key)?.name ?? null
  return name === null || typeof name === 'string' ? name : nameOf(name, survey.default_language, key)
}

/** Where a problem is. The last part of `where` is the language, if a text is missing. */
function spotOf({ code, where }: Problem): Spot | null {
  const [part, key] = startOf(where)
  const section = PARTS[part]?.section
  if (!section) return null
  return {
    section,
    question: part === 'questions' ? key : null,
    questionnaire: part === 'questionnaires' ? key : null,
    language: code === 'text_missing' ? where.slice(where.lastIndexOf('.') + 1) : null,
  }
}

/** What keeps a survey from being published: one entry for each question, station or text. */
export function gapsIn(survey: SurveyDocument, problems: readonly Problem[]): Gap[] {
  const gaps = new Map<string, Gap>()
  for (const problem of problems) {
    const [part, key] = startOf(problem.where)
    const own = ownName(survey, part, key)
    const id = own === null ? part : `${part}.${key}`
    const known = gaps.get(id)
    if (known) known.problems.push(problem)
    else {
      const name = own ?? PARTS[part]?.name ?? t('App texts')
      gaps.set(id, { name, problems: [problem], spot: spotOf(problem) })
    }
  }
  return [...gaps.values()]
}
