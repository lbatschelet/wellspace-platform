import {
  type Floor,
  type Question,
  type Questionnaire,
  type Slot,
  type Station,
  type SurveyDocument,
  type Text,
  textIn,
} from '@wellspace/api'
import { scaleOf } from '@wellspace/questions'
import { toKey } from '@wellspace/questions/editors'
import { studioLanguage } from '@wellspace/words'

import { t } from '../words'

const NAMES = new Intl.DisplayNames([studioLanguage()], { type: 'language' })

/** Languages a survey can have, named in the person's own. */
export const LANGUAGES = ['de', 'fr', 'it', 'rm', 'en', 'es', 'pt', 'sq', 'tr', 'uk'].map((code) => ({
  code,
  name: String(NAMES.of(code)),
}))

export function newSurvey(title: string): SurveyDocument {
  return {
    format: 1,
    title: { de: title },
    languages: ['de'],
    default_language: 'de',
    info: {},
    logos: [],
    consent: {},
    place: null,
    questions: [],
    questionnaires: [{ key: 'main', name: t('Main'), slots: [], retired: false }],
    default_questionnaire: 'main',
    stations: [],
    floors: [],
    others_answers: { shown: false, questions: [], approval: true },
    marker_question: null,
    palette: 'default',
  }
}

/** What to call something that has a name in several languages. Its key, as long as it has none. */
export function nameOf(text: Text, language: string, key: string): string {
  return textIn(text, language, language) || key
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

/** The questionnaire that was chosen, or else the default one. Without a default it is the first. */
export function questionnaireOf(survey: SurveyDocument, chosen: string | null): Questionnaire {
  const find = (key: string | null | undefined) => survey.questionnaires.find((entry) => entry.key === key)
  return (
    find(chosen) ??
    find(survey.default_questionnaire) ??
    survey.questionnaires[0] ??
    newQuestionnaire(survey, t('Main'))
  )
}

/** Puts a questionnaire in the place of the one with the same key, or behind the others. */
export function withQuestionnaire(survey: SurveyDocument, entry: Questionnaire): SurveyDocument {
  const { questionnaires } = survey
  const known = keysOf(questionnaires).includes(entry.key)
  return { ...survey, questionnaires: known ? replaced(questionnaires, entry) : [...questionnaires, entry] }
}

export const fixedSlot = (question: string): Slot => ({ kind: 'fixed', question, required: false })

/** Adds a question to the survey, and has it asked at the end of a questionnaire. */
export function withQuestion(
  survey: SurveyDocument,
  question: Question,
  chosen: string | null = null,
): SurveyDocument {
  const asking = questionnaireOf(survey, chosen)
  return {
    ...withQuestionnaire(survey, { ...asking, slots: [...asking.slots, fixedSlot(question.key)] }),
    questions: [...survey.questions, question],
    // Markers need a colour from somewhere: the first question with a scale is a good start.
    marker_question: survey.marker_question ?? (scaleOf(question) ? question.key : null),
  }
}

function namedAsCopy(text: Text, language: string, key: string): Text {
  return { ...text, [language]: t('{name} (copy)', { name: nameOf(text, language, key) }) }
}

/** Puts a copy of a question behind it, and has it asked wherever the question is asked. */
export function withCopy(survey: SurveyDocument, question: Question, copyKey: string): SurveyDocument {
  const copy = {
    ...question,
    key: copyKey,
    label: namedAsCopy(question.label, survey.default_language, question.key),
  }
  const both = (key: string) => (key === question.key ? [key, copyKey] : [key])
  return {
    ...survey,
    questions: survey.questions.flatMap((entry) => (entry.key === question.key ? [entry, copy] : [entry])),
    questionnaires: survey.questionnaires.map((entry) => ({
      ...entry,
      slots: entry.slots.flatMap((slot): Slot[] =>
        slot.kind === 'pool'
          ? [{ ...slot, questions: slot.questions.flatMap(both) }]
          : both(slot.question).map((key) => ({ ...slot, question: key })),
      ),
    })),
  }
}

/** The same survey under another title, to be changed on its own. */
export function copied(survey: SurveyDocument): SurveyDocument {
  return { ...survey, title: namedAsCopy(survey.title, survey.default_language, t('Survey')) }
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
    ...unseenByOthers(survey, key),
  }
}

/** Changes a question. What is about the person is no longer shown to other participants. */
export function withChanged(survey: SurveyDocument, question: Question): SurveyDocument {
  return {
    ...survey,
    questions: replaced(survey.questions, question),
    ...(question.about_person && unseenByOthers(survey, question.key)),
  }
}

/** Others see the colour of a marker, and the answers that were chosen for them. */
function unseenByOthers(survey: SurveyDocument, key: string) {
  return {
    marker_question: survey.marker_question === key ? null : (survey.marker_question ?? null),
    others_answers: {
      ...survey.others_answers,
      questions: survey.others_answers.questions.filter((other) => other !== key),
    },
  }
}

/** Asks a question no longer, neither by itself nor in a random draw. */
export function withoutSlots(slots: readonly Slot[], key: string): Slot[] {
  return slots.flatMap((slot) => {
    if (slot.kind === 'pool') return { ...slot, questions: slot.questions.filter((other) => other !== key) }
    return slot.question === key ? [] : slot
  })
}

export function newQuestionnaire(survey: SurveyDocument, name: string): Questionnaire {
  return {
    key: toKey(name, keysOf(survey.questionnaires)),
    name,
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

/** Its heights are measured in the place. Until then it has none. */
export function newFloor(survey: SurveyDocument, name: string): Floor {
  return {
    key: toKey(name, keysOf(survey.floors)),
    name: { [survey.default_language]: name },
    lowest: 0,
    highest: 0,
  }
}

export const hasHeights = ({ lowest, highest }: Pick<Floor, 'lowest' | 'highest'>) => lowest < highest

/** A language with answers behind it stays; the default language cannot go. */
export function withLanguage(survey: SurveyDocument, code: string, on: boolean): SurveyDocument {
  const rest = survey.languages.filter((language) => language !== code)
  return { ...survey, languages: on ? [...rest, code] : rest }
}
