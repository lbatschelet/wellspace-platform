import type { Question, Questionnaire, Slot, Station, SurveyDocument } from '@wellspace/api'
import { toKey } from '@wellspace/questions/editors'

export const LANGUAGES = [
  { code: 'de', name: 'German' },
  { code: 'fr', name: 'French' },
  { code: 'it', name: 'Italian' },
  { code: 'rm', name: 'Romansh' },
  { code: 'en', name: 'English' },
  { code: 'es', name: 'Spanish' },
  { code: 'pt', name: 'Portuguese' },
  { code: 'sq', name: 'Albanian' },
  { code: 'tr', name: 'Turkish' },
  { code: 'uk', name: 'Ukrainian' },
]

export function newSurvey(title: string): SurveyDocument {
  return {
    format: 1,
    title: { de: title },
    languages: ['de'],
    default_language: 'de',
    info: {},
    consent: {},
    place: null,
    questions: [],
    questionnaires: [{ key: 'main', name: 'Main', display: 'scroll', slots: [], retired: false }],
    default_questionnaire: 'main',
    stations: [],
    others_answers: { shown: false, questions: [], approval: true },
    marker_question: null,
    palette: 'default',
    accent: null,
  }
}

interface Keyed {
  key: string
}

export function replaced<Entry extends Keyed>(entries: readonly Entry[], entry: Entry): Entry[] {
  return entries.map((other) => (other.key === entry.key ? entry : other))
}

export function keysOf(entries: readonly Keyed[]): string[] {
  return entries.map((entry) => entry.key)
}

export function slotQuestions(slot: Slot): string[] {
  return slot.kind === 'fixed' ? [slot.question] : slot.questions
}

/** Adds a question to the library and, so that it is seen at once, to the default questionnaire. */
export function withQuestion(survey: SurveyDocument, question: Question): SurveyDocument {
  return {
    ...survey,
    questions: [...survey.questions, question],
    questionnaires: survey.questionnaires.map((entry) =>
      entry.key === survey.default_questionnaire
        ? { ...entry, slots: [...entry.slots, { kind: 'fixed', question: question.key, required: false }] }
        : entry,
    ),
    // Markers need a colour from somewhere: the first slider is a good start.
    marker_question: survey.marker_question ?? (question.type === 'slider' ? question.key : null),
  }
}

/** Removes a question everywhere it is used. */
export function withoutQuestion(survey: SurveyDocument, key: string): SurveyDocument {
  return {
    ...survey,
    questions: survey.questions.filter((question) => question.key !== key),
    questionnaires: survey.questionnaires.map((entry) => ({
      ...entry,
      slots: withoutSlots(entry.slots, key),
    })),
    marker_question: survey.marker_question === key ? null : (survey.marker_question ?? null),
    others_answers: {
      ...survey.others_answers,
      questions: survey.others_answers.questions.filter((other) => other !== key),
    },
  }
}

function withoutSlots(slots: readonly Slot[], key: string): Slot[] {
  return slots
    .map((slot) =>
      slot.kind === 'pool' ? { ...slot, questions: slot.questions.filter((other) => other !== key) } : slot,
    )
    .filter((slot) => slot.kind === 'pool' || slot.question !== key)
}

export function newQuestionnaire(survey: SurveyDocument, name: string): Questionnaire {
  return {
    key: toKey(name, keysOf(survey.questionnaires)),
    name,
    display: 'scroll',
    slots: [],
    retired: false,
  }
}

export function newStation(survey: SurveyDocument, name: string): Station {
  return {
    key: toKey(name, keysOf(survey.stations)),
    name: { [survey.default_language]: name },
    position: null,
    view: null,
    questionnaire: null,
    retired: false,
  }
}

/** A language with answers behind it stays; the default language cannot go. */
export function withLanguage(survey: SurveyDocument, code: string, on: boolean): SurveyDocument {
  const rest = survey.languages.filter((language) => language !== code)
  return { ...survey, languages: on ? [...rest, code] : rest }
}
