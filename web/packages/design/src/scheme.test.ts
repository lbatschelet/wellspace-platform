import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, it } from 'vitest'

import { contrast, type Scheme, schemeFrom, SCHEMES, schemeStyle, scalesFor } from './scheme'

/** 216 colours, evenly spread over everything a screen can show. */
const EVERY_COLOUR = [0, 51, 102, 153, 204, 255].flatMap((red, _, steps) =>
  steps.flatMap((green) =>
    steps.map((blue) => `#${[red, green, blue].map((part) => part.toString(16).padStart(2, '0')).join('')}`),
  ),
)

function expectReadable(scheme: Scheme) {
  const style = schemeStyle(scheme)
  expect(contrast(style['--on-field'], style['--field'])).toBeGreaterThanOrEqual(4.5)
  expect(contrast(style['--on-field'], style['--field-shade'])).toBeGreaterThanOrEqual(4.5)
}

it.each(Object.entries(SCHEMES))('keeps text readable in the scheme %s', (_, scheme) => {
  expectReadable(scheme)
})

it('keeps text readable on any colour a project may choose', () => {
  for (const colour of EVERY_COLOUR) expectReadable(schemeFrom(colour))
})

it('measures contrast from none to black on white', () => {
  expect(contrast('#336699', '#336699')).toBe(1)
  expect(contrast('#000000', '#ffffff')).toBeCloseTo(21)
})

it('proposes answer colours that cannot be mistaken for the project', () => {
  expect(['default', 'redYellowBlue', 'warmCool']).not.toContain(scalesFor(SCHEMES.lake.field)[0])
  expect(['purpleGreen', 'pinkGreen', 'brownTeal']).not.toContain(scalesFor(SCHEMES.forest.field)[0])
  expect(scalesFor('#2166ac')).toHaveLength(7)
})

it('starts with the same scheme in the styles as in the code', () => {
  const css = readFileSync(resolve(import.meta.dirname, 'tokens.css'), 'utf8')
  for (const [name, colour] of Object.entries(schemeStyle(SCHEMES.lake))) {
    expect(css).toContain(`${name}: ${colour};`)
  }
})

it('gives grey projects every scale, since no hue is close to grey', () => {
  expect(scalesFor('#777777')).toHaveLength(7)
  expect(scalesFor('#ff0000').at(-1)).toMatch(/default|warmCool|redYellowBlue/)
})
