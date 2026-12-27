import type { Problem } from '@wellspace/api'
import { fill, studioLanguage } from '@wellspace/words'

/** What the server and the 3D worker report, by code. {0} is the first name or number in the English text. */
const GERMAN: Partial<Record<string, string>> = {
  address_taken: 'Diese Webadresse ist schon vergeben.',
  address_not_official: 'Die Quelle verweist auf eine Adresse, die nicht auf ihrem Datenblatt steht.',
  already_published: '«{0}» wurde schon veröffentlicht. Lege es still, statt es zu löschen.',
  another_file: 'Diese Nummer gehört schon zu einer anderen Datei.',
  area_size: 'Das Gebiet muss zwischen 1 m² und 4 km² gross sein.',
  area_too_large:
    'Das Gebiet ist {0} m lang. Möglich sind höchstens {1} m, damit Handys es zeigen können. Zeichne ein kleineres.',
  bad_place: 'Bei uns ist etwas schiefgegangen. Bitte versuche es noch einmal.',
  bad_result: 'Bei uns ist etwas schiefgegangen. Bitte versuche es noch einmal.',
  changed_meanwhile:
    'Jemand anderes hat inzwischen gespeichert. Lade die neue Fassung, bevor du weitermachst.',
  closed: 'Diese Umfrage ist geschlossen.',
  consent_missing: 'Zum Mitmachen braucht es deine Einwilligung.',
  crossing_boundary: 'Der Umriss kreuzt sich selbst. Zieh die Ecken auseinander.',
  default_language: 'Die Standardsprache fehlt unter den Sprachen.',
  default_questionnaire: 'Wähle einen Standard-Fragebogen.',
  duplicate_option: 'Zwei Antwortmöglichkeiten haben denselben Schlüssel.',
  duplicate_statement: 'Zwei Aussagen haben denselben Schlüssel.',
  empty_model: 'Die Datei enthält keine Flächen. Prüfe, was du für den Export ausgewählt hast.',
  empty_range: 'Der tiefste Wert muss unter dem höchsten liegen.',
  file_about_person: 'Eine Datei gehört zu einer Stelle. Schalte hier «Zur Person» aus.',
  file_missing: 'Die Datei fehlt. Sende sie noch einmal.',
  file_too_large: 'Die Datei ist grösser als {0} MB. Verkleinere zuerst das Modell.',
  files_missing:
    'Das Modell verweist auf Dateien, die nicht dabei sind. Exportiere es als eine einzige GLB-Datei, mit den Bildern darin.',
  floor_heights: 'Miss das Stockwerk aus: Es muss weiter oben enden, als es beginnt.',
  internal_error: 'Bei uns ist etwas schiefgegangen. Wir sehen es uns an.',
  interrupted: 'Der Import wurde mehrmals unterbrochen. Bitte starte ihn neu.',
  invalid: 'Eine Angabe stimmt so nicht. Bitte prüfe deine Eingaben.',
  invalid_answer: 'Diese Antwort passt nicht zur Frage.',
  invalid_job: 'Der Import konnte wegen eines Fehlers bei uns nicht starten.',
  last_owner: 'Ein Projekt braucht mindestens eine Projektleitung. Gib zuerst jemand anderem diese Rolle.',
  marker_question: 'Die Farbe der Markierungen kommt von einer Frage mit Skala.',
  model_is_flat: 'Von oben gesehen ist das Modell nur eine Linie. Prüfe, was oben ist.',
  model_missing: 'Wähle eine Modelldatei.',
  model_outside_boundary:
    'Das Modell liegt ausserhalb des Umrisses. Prüfe die drei Stellen oder zeichne den Umriss neu.',
  model_too_detailed:
    'Das Modell hat mehr als {0} Millionen Dreiecke. Vereinfache es in deinem 3D-Programm (oft «decimate» genannt) und lade es neu hoch.',
  model_too_large: 'Das Modell ist grösser als {0} MB. Exportiere es mit weniger Details.',
  about_person_shown: 'Die Frage «{0}» ist zur Person. Andere dürfen die Antworten nicht sehen.',
  only_about_person: 'Füge eine Frage zum Ort hinzu. Ab der zweiten Stelle bleiben sonst keine Fragen übrig.',
  no_questions: 'Füge mindestens eine Frage hinzu.',
  no_scale:
    'Die drei Stellen liegen aufeinander, darum sind Grösse und Richtung unbekannt. Nimm Stellen, die weit auseinanderliegen, etwa Gebäudeecken.',
  no_space: 'Im Moment hat es keinen Platz für Dateien. Die Antworten kommen trotzdem an.',
  no_statements: 'Füge mindestens eine Aussage hinzu.',
  not_allowed: 'Deine Rolle erlaubt das nicht.',
  not_found: 'Das gibt es nicht.',
  not_glb: 'Das ist keine GLB-Datei. Exportiere das Modell als «glTF binary (.glb)».',
  not_published: 'Veröffentliche zuerst die Umfrage.',
  not_shown: 'Es gibt Antworten auf Fragen, die nicht gezeigt wurden.',
  not_the_beginning: 'Der schräge Teil muss der Anfang des Projektnamens sein, aber nicht der ganze Name.',
  outside: 'Die Station liegt ausserhalb des Orts.',
  outside_the_source: 'Die Kartenquelle deckt nicht das ganze Gebiet ab. Wähle eine andere.',
  no_space_for_picture: 'Im Moment hat es keinen Platz für weitere Bilder.',
  picture_not_ready: 'Ein Bild ist noch nicht bereit. Warte einen Moment oder wähle es neu.',
  picture_too_large: 'Ein Bild im Modell ist grösser als 8192 mal 8192 Pixel. Verkleinere es.',
  place_missing: 'Wähle einen Ort, dessen Import fertig ist.',
  place_too_large:
    'Auch verkleinert ist der Ort {0} MB gross. Möglich sind höchstens {1} MB. Entferne Details, die niemand braucht, etwa Möbel oder Schrauben, oder nimm ein kleineres Gebiet.',
  pool_too_small: 'Es sollen mehr Fragen gezogen werden, als die Auswahl enthält.',
  position_missing: 'Setze die Position der Station.',
  question_gone: 'Die Frage «{0}» gibt es nicht mehr, oder sie ist stillgelegt.',
  question_twice: 'Die Frage «{0}» kommt mehr als einmal vor.',
  questionnaire_gone: 'Den Fragebogen gibt es nicht mehr, oder er ist stillgelegt.',
  reason_missing: 'Gib einen Grund an.',
  reference_points_do_not_fit:
    'Die drei Stellen passen nicht zusammen: Eine liegt {0} m neben ihrem Platz. Prüfe, ob jede im Modell und auf der Karte dieselbe ist und was oben ist.',
  source_changed:
    'Die Kartenquelle hat sich geändert. Wir müssen Wellspace anpassen. Bereits importierte Orte funktionieren weiter.',
  source_unreachable:
    'Die Kartenquelle antwortet gerade nicht. Bitte versuche es später noch einmal. Bereits importierte Orte funktionieren weiter.',
  step_too_large: 'Der Schritt ist grösser als die ganze Skala.',
  takes_no_file: 'Diese Frage nimmt keine Datei an.',
  text_missing: 'Der Text fehlt in «{0}».',
  timed_out: 'Der Import dauerte zu lange und wurde abgebrochen. Bitte versuche es noch einmal.',
  too_few_options: 'Biete mehr Antwortmöglichkeiten an.',
  too_little_contrast:
    'Text in diesen Farben ist zu schwer lesbar. Wähle Farben, die sich in der Helligkeit stärker unterscheiden.',
  too_many: 'Zu viele Versuche. Bitte warte eine Weile.',
  too_many_files: 'Mehr Dateien haben hier keinen Platz. Die Antworten kommen trotzdem an.',
  too_many_objects:
    'Das Modell hat zu viele einzelne Objekte. Füge sie zusammen und versuche es noch einmal.',
  too_many_pictures: 'Biete höchstens {0} Bilder an.',
  too_much_work:
    'Der Import dauerte zu lange oder brauchte zu viel Speicher, darum haben wir ihn abgebrochen. Nimm ein einfacheres Modell oder ein kleineres Gebiet.',
  type_changed: '«{0}» wurde schon als andere Art veröffentlicht. Lege eine neue Frage an.',
  unknown_floor: 'Wähle eines der Stockwerke dieser Umfrage.',
  unknown_source: 'Diese Kartenquelle gibt es nicht. Wähle eine aus der Liste.',
  unreadable_file: 'Die Datei lässt sich nicht lesen. Exportiere das Modell noch einmal als GLB.',
  unsupported_feature:
    'Die Datei nutzt etwas, das Wellspace nicht lesen kann. Exportiere das Modell ohne Komprimierung und Zusatzfunktionen.',
  upload_damaged: 'Die Datei hat sich unterwegs verändert. Bitte lade sie noch einmal hoch.',
  email_taken: 'Zu dieser E-Mail gibt es schon ein Konto.',
  gaps_changed: 'Der Text braucht genau diese Lücken: {0}.',
  text_unknown: 'Den Text «{0}» gibt es nicht.',
  words_missing: 'In «{1}» fehlen {0} App-Texte. Ergänze sie auf der Seite «App-Texte».',
  upload_too_large: 'Die Datei darf höchstens {0} MB gross sein.',
  wrong_passkey: 'Dieser Passkey öffnet hier kein Konto.',
  passkey_too_late: 'Das hat zu lange gedauert. Bitte versuche es noch einmal.',
  passkey_known: 'Diesen Passkey gibt es schon.',
  last_passkey: 'Das ist dein einziger Passkey. Füge zuerst einen anderen hinzu.',
  own_account: 'Dein eigenes Konto kannst du nicht sperren.',
  other_account: 'Diese Einladung ist für «{0}». Melde dich mit jenem Konto an.',
}

/** A problem in the person's language. An unknown one stays English: better than hiding it. */
export function explain({ code, message }: Pick<Problem, 'code' | 'message'>): string {
  const german = studioLanguage() === 'de' ? GERMAN[code] : undefined
  if (german === undefined) return message
  const given = [...message.matchAll(/“([^”]*)”|\d+(?:\.\d+)?/g)].map(([whole, name]) => name ?? whole)
  return fill(german, Object.fromEntries(given.entries()))
}
