/** What the app says around questions, short. */
export const WORDS = {
  noNames: 'Keine Namen',
  otherText: 'Bitte angeben',
  photo: 'Foto',
  photoChoose: 'Bild wählen',
  photoFailed: 'Nicht lesbar',
  photoHint: 'Keine Gesichter',
  photoReading: 'Moment',
  photoRemove: 'Foto entfernen',
  photoTake: 'Foto machen',
  photoWords: 'In Worten',
  rankingHint: 'Tippe {n} an',
  rankingPlace: 'Platz {n}',
  sliderHint: 'Skala antippen',
  spotsAnother: 'Noch eine Stelle',
  spotsMost: 'Höchstens {n}',
  spotsName: 'Stelle {n}',
  spotsPoint: 'Stelle zeigen',
  spotsRemove: 'Stelle {n} weg',
  spotsWhy: 'Warum hier?',
  voice: 'Sprachmemo',
  voiceDenied: 'Mikrofon gesperrt',
  voiceFailed: 'Nicht geklappt',
  voiceHint: 'Keine fremden Gespräche',
  voiceRecord: 'Aufnehmen',
  voiceRemove: 'Aufnahme löschen',
  voiceRunning: 'Erst beenden',
  voiceStop: 'Beenden',
  voiceWords: 'In Worten, ohne Ton',
}

/** For questions that nobody answers on a map. */
export const noMap = () => Promise.resolve(null)
