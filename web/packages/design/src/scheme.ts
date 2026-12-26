import { scaleColour, SCALES, type ScaleName } from './scales'

/** A project's colour, and what goes on it. Colours are written as #rrggbb. */
export interface Scheme {
  field: string
  onField: string
}

/** Pairs to start from. Each is two colours that carry a whole question sheet between them. */
export const SCHEMES = {
  lake: { field: '#2166ac', onField: '#ffffff' },
  forest: { field: '#0e4a3b', onField: '#d8f26e' },
  sun: { field: '#ffd21f', onField: '#111111' },
  brick: { field: '#c2331a', onField: '#fff1e6' },
  plum: { field: '#4a1a5c', onField: '#ffc4e4' },
  blossom: { field: '#ffb5cd', onField: '#4d0a26' },
  ice: { field: '#bfe4f4', onField: '#0b2b49' },
  night: { field: '#1c1c1c', onField: '#ffffff' },
} as const satisfies Record<string, Scheme>

export type SchemeName = keyof typeof SCHEMES

/** Red, green and blue, each from 0 to 255. */
type Parts = [number, number, number]

const part = (colour: string, at: number) => parseInt(colour.slice(at, at + 2), 16)
const parts = (colour: string): Parts => [part(colour, 1), part(colour, 3), part(colour, 5)]

/** `share` of the second colour in the first. */
function mix(colour: string, other: string, share: number): string {
  const mixed = [1, 3, 5].map((at) => part(colour, at) * (1 - share) + part(other, at) * share)
  return `#${mixed.map((each) => Math.round(each).toString(16).padStart(2, '0')).join('')}`
}

/** How much light one part gives off, from 0 to 1. */
function light(part: number): number {
  const share = part / 255
  return share <= 0.04045 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4
}

function brightness(colour: string): number {
  const [red, green, blue] = parts(colour)
  return 0.2126 * light(red) + 0.7152 * light(green) + 0.0722 * light(blue)
}

/** How well one colour can be read on another, from 1 to 21. Text needs 4.5. */
export function contrast(one: string, other: string): number {
  const [a, b] = [brightness(one), brightness(other)]
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

/** A readable scheme from any colour: black or white on it, whichever can be read better. */
export function schemeFrom(field: string): Scheme {
  const onField = contrast(field, '#ffffff') >= contrast(field, '#000000') ? '#ffffff' : '#000000'
  return { field, onField }
}

/** What to set as style on the page's root, or on an element with `data-scheme`. */
export function schemeStyle({ field, onField }: Scheme) {
  // Away from the text colour, so that text on it is even easier to read.
  const away = brightness(onField) > brightness(field) ? '#000000' : '#ffffff'
  return { '--field': field, '--on-field': onField, '--field-shade': mix(field, away, 0.2) }
}

/** The hue as an arrow: its length says how colourful the colour is. */
function hue(colour: string): [number, number] {
  const [red, green, blue] = parts(colour)
  return [red - (green + blue) / 2, ((green - blue) * Math.sqrt(3)) / 2]
}

/** From -1, opposite hues, to 1, the same hue. */
function likeness(one: string, other: string): number {
  const [a, b] = [hue(one), hue(other)]
  const length = Math.hypot(...a) * Math.hypot(...b)
  return length < 1 ? 0 : (a[0] * b[0] + a[1] * b[1]) / length
}

/**
 * The colour scales for answers, the one that is easiest to tell from the project's colour first. If "very
 * good" looked like the project itself, the survey would seem to have an opinion.
 */
export function scalesFor(field: string): ScaleName[] {
  // The four strong colours of the ten, without the very dark and the pale ones.
  const closest = (scale: ScaleName) =>
    Math.max(...[1, 2, 7, 8].map((at) => likeness(field, scaleColour(scale, at / 9))))
  return (Object.keys(SCALES) as ScaleName[]).sort((a, b) => closest(a) - closest(b))
}
