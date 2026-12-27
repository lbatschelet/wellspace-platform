import { Color } from 'three'

/** What the pieces of a place are, as far as their colours go. */
export type Kind = 'photo' | 'tree' | 'thing'

/** Above the place, and what everything outside the boundary fades into. */
export const SKY = '#cde4ec'

/** What a colour is multiplied by where the sun does not reach. A little blue, as under a clear sky. */
export const IN_THE_SHADE = [0.68, 0.73, 0.83] as const

/** The ground, from its shadows to full light. Light enough for black text, pale enough for answers to stand out. */
export const GROUND = {
  street: ['#ccc9c3', '#f6f4ed'],
  green: ['#a8cc94', '#cce6ad'],
} as const

const colour = (hex: string) => {
  const { r, g, b } = new Color(hex).convertLinearToSRGB()
  return `vec3(${[r, g, b].map((part) => part.toFixed(3)).join(', ')})`
}
const range = ([dark, light]: readonly [string, string]) => `mix(${colour(dark)}, ${colour(light)}, light)`

const HELPERS = `
// How bright the eye sees red, green and blue.
float brightness(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
// Keeps the hue, lifts the shadows, and makes the colour a little stronger.
vec3 fresher(vec3 was, float lift, float strength) {
  float before = brightness(was);
  return mix(vec3(before), was, strength) / max(before, 0.01) * pow(before, lift);
}`

/**
 * One function for each kind that turns a colour of the 3D files into the one on the screen. The aerial image
 * only says where it is green and how light it is: its cars and shadows would compete with the answers.
 * Everything else keeps its own colour, fresher and with softer shadows.
 */
export const PAINTS: Record<Kind, string> = {
  photo: `${HELPERS}
vec3 paint(vec3 was) {
  float light = smoothstep(0.05, 0.75, brightness(was));
  float green = smoothstep(0.012, 0.055, was.g - max(was.r, was.b));
  return mix(${range(GROUND.street)}, ${range(GROUND.green)}, green);
}`,
  tree: `${HELPERS}
vec3 paint(vec3 was) {
  vec3 tint = mix(vec3(0.80, 0.93, 1.12), vec3(1.0, 1.03, 1.12), vTree);
  return clamp(fresher(was, 0.5, 1.15) * tint, 0.0, 1.0);
}`,
  thing: `${HELPERS}
vec3 paint(vec3 was) {
  return clamp(fresher(was, 0.55, 1.0), 0.0, 1.0);
}`,
}
