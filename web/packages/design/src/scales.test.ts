import { expect, it } from 'vitest'

import { position, scaleColour, scaleGradient, SCALES } from './scales'

it('keeps the seven colour scales of the running surveys, each with ten colours', () => {
  const scales = Object.values(SCALES).map((colours) => colours.split(' '))
  expect(scales).toHaveLength(7)
  for (const colours of scales) expect(colours).toHaveLength(10)
})

it('gives the end colours at the ends, and nothing beyond them', () => {
  expect(scaleColour('default', 0)).toBe('#67001f')
  expect(scaleColour('default', 1)).toBe('#053061')
  expect(scaleColour('default', -3)).toBe('#67001f')
  expect(scaleColour('default', 7)).toBe('#053061')
})

it('runs a gradient from the low to the high end', () => {
  expect(scaleGradient('warmCool')).toMatch(/^linear-gradient\(90deg, #b40426, .*, #3b4cc0\)$/)
})

it('places a value between its ends', () => {
  expect(position(3, 1, 5)).toBe(0.5)
  expect(position(9, 1, 5)).toBe(1)
  expect(position(1, 1, 1)).toBe(0)
})

it('takes the closest of the ten colours in between', () => {
  const colours = SCALES.default.split(' ')
  expect(colours.map((_, index) => scaleColour('default', index / 9))).toEqual(colours)
  expect(scaleColour('default', 0.49)).toBe(colours[4])
})
