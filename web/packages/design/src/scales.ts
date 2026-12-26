/**
 * The colours of answers, from the low to the high end, taken over from the running surveys. Pale in the
 * middle and dark at both ends, in pairs of hues that people with colour blindness can tell apart.
 */
export const SCALES = {
  default: '#67001f #b2182b #d6604d #f4a582 #fddbc7 #d1e5f0 #92c5de #4393c3 #2166ac #053061',
  brownTeal: '#543005 #8c510a #bf812d #dfc27d #f6e8c3 #c7eae5 #80cdc1 #35978f #01665e #003c30',
  purpleGreen: '#40004b #762a83 #9970ab #c2a5cf #e7d4e8 #d9f0d3 #a6dba0 #5aae61 #1b7837 #00441b',
  orangePurple: '#7f3b08 #b35806 #e08214 #fdb863 #fee0b6 #d8daeb #b2abd2 #8073ac #542788 #2d004b',
  pinkGreen: '#8e0152 #c51b7d #de77ae #f1b6da #fde0ef #e6f5d0 #b8e186 #7fbc41 #4d9221 #276419',
  warmCool: '#b40426 #d95847 #f18d6f #f7b89c #edd1c2 #c9d7f0 #a4c2fe #7da0f9 #5977e3 #3b4cc0',
  redYellowBlue: '#a50026 #d73027 #f46d43 #fdae61 #fee090 #e0f3f8 #abd9e9 #74add1 #4575b4 #313695',
} as const

export type ScaleName = keyof typeof SCALES

/** From one colour to the next: seven letters and the space between them. */
const STRIDE = 8

const clamp = (at: number) => Math.min(1, Math.max(0, at))

/** The colour at a point between 0 (low end) and 1 (high end). */
export function scaleColour(scale: ScaleName, at: number): string {
  const colours = SCALES[scale]
  const last = Math.floor(colours.length / STRIDE)
  const from = Math.round(clamp(at) * last) * STRIDE
  return colours.slice(from, from + STRIDE - 1)
}

export function scaleGradient(scale: ScaleName): string {
  return `linear-gradient(90deg, ${SCALES[scale].replaceAll(' ', ', ')})`
}

/** Where a value lies between two ends, from 0 to 1. */
export function position(value: number, min: number, max: number): number {
  return max > min ? clamp((value - min) / (max - min)) : 0
}
