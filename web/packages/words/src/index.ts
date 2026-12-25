/**
 * The studio's own words in several languages. The English text stands in the code, where one reads it;
 * a dictionary holds the others. The compiler complains about a text that is not in the dictionary.
 */
export const STUDIO_LANGUAGES = [
  { code: 'de', name: 'Deutsch' },
  { code: 'en', name: 'English' },
] as const

export type StudioLanguage = (typeof STUDIO_LANGUAGES)[number]['code']

const MEMORY = 'wellspace-studio-language'
let current: StudioLanguage | null = null

function known(code: string | null): StudioLanguage | null {
  return STUDIO_LANGUAGES.find((language) => language.code === code)?.code ?? null
}

/** What the person chose on this device, or else what their browser speaks. */
export function studioLanguage(): StudioLanguage {
  current ??= known(localStorage.getItem(MEMORY)) ?? known(navigator.language.slice(0, 2)) ?? 'en'
  return current
}

/** Texts already on the screen stay as they are: load the page again afterwards. */
export function setStudioLanguage(language: StudioLanguage): void {
  localStorage.setItem(MEMORY, language)
  current = language
}

type Values = Record<string, string | number>

/** Puts values into a text: “{n} of {total}”. */
export function fill(text: string, values: Values): string {
  return text.replaceAll(/\{(\w+)\}/g, (gap, name: string) => String(values[name] ?? gap))
}

/** Makes the function that says a text in the person's language. */
export function translator<English extends string>(german: Record<English, string>) {
  return (text: English, values: Values = {}): string =>
    fill(studioLanguage() === 'de' ? german[text] : text, values)
}
