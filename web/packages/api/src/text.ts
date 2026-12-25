/** A text in several languages. */
export type Text = Record<string, string>

/** The text in the wanted language, or in the survey's default language where the translation is missing. */
export function textIn(text: Text | undefined, language: string, fallback: string): string {
  return [text?.[language], text?.[fallback]].map((entry) => entry?.trim()).find(Boolean) ?? ''
}
