import { type Survey, textIn } from '@wellspace/api'

/** What the app itself says, in one language. The texts come with the survey, from the database of the server. */
export type Words = Record<keyof Survey['words'], string>

export function wordsOf(survey: Survey, language: string): Words {
  const said = Object.entries(survey.words).map(([key, text]) => [
    key,
    textIn(text, language, survey.default_language),
  ])
  return Object.fromEntries(said) as Words
}

/** All that the app knows without a survey: what it says when it cannot get one. */
const ALONE = {
  de: {
    failed: 'Das hat nicht geklappt. Bitte versuche es noch einmal.',
    notFound: 'Unter dieser Adresse gibt es keine Umfrage.',
    report: 'Problem melden',
    retry: 'Noch einmal versuchen',
  },
  en: {
    failed: 'That did not work. Please try again.',
    notFound: 'There is no survey at this address.',
    report: 'Report a problem',
    retry: 'Try again',
  },
  fr: {
    failed: 'Cela n’a pas marché. Essaie encore une fois.',
    notFound: 'Il n’y a pas de sondage à cette adresse.',
    report: 'Signaler un problème',
    retry: 'Réessayer',
  },
  it: {
    failed: 'Non ha funzionato. Riprova.',
    notFound: 'A questo indirizzo non c’è nessun sondaggio.',
    report: 'Segnala un problema',
    retry: 'Riprova',
  },
}

/** `de` for `de-CH`. */
export const withoutRegion = (language: string) => language.replace(/-.*/, '')

/** In English for everybody whose language is not among the four. */
export function wordsAlone(language: string) {
  return (ALONE as Partial<Record<string, typeof ALONE.en>>)[withoutRegion(language)] ?? ALONE.en
}

export function languageName(code: string): string {
  try {
    return String(new Intl.DisplayNames([code], { type: 'language' }).of(code))
  } catch {
    return code
  }
}
