import { studioLanguage } from '@wellspace/words'

const GERMAN: Partial<Record<string, string>> = {
  'answers.approved': 'Antworten freigegeben',
  'answers.downloaded': 'Antworten heruntergeladen',
  'answers.rejected': 'Antworten abgelehnt',
  'answers.set_aside': 'Antworten ausgenommen',
  'answers.taken_back': 'Antworten zurückgenommen',
  'answers.waiting': 'Freigabe zurückgesetzt',
  'file.removed': 'Foto oder Aufnahme entfernt',
  'member.changed': 'Rolle geändert',
  'member.invited': 'Person eingeladen',
  'member.joined': 'Person beigetreten',
  'member.uninvited': 'Einladung zurückgezogen',
  'picture.added': 'Bild hinzugefügt',
  'place.changed': 'Ort geändert',
  'place.created': 'Ort angelegt',
  'place.import_started': 'Import gestartet',
  'project.changed': 'Projekt geändert',
  'project.created': 'Projekt angelegt',
  'project.deleted': 'Projekt gelöscht',
  'project.restored': 'Projekt zurückgeholt',
  'words.changed': 'App-Texte geändert',
  'survey.closed': 'Umfrage geschlossen',
  'survey.created': 'Umfrage angelegt',
  'survey.opened': 'Umfrage geöffnet',
  'survey.published': 'Umfrage veröffentlicht',
  'survey.saved': 'Umfrage gespeichert',
}

/** The name of a recorded action: “survey.published” becomes “Survey published”. */
export function actionName(action: string): string {
  const words = action.replaceAll(/[._]/g, ' ')
  const english = words.charAt(0).toUpperCase() + words.slice(1)
  return studioLanguage() === 'de' ? (GERMAN[action] ?? english) : english
}
