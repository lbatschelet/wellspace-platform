import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, it } from 'vitest'

const css = readFileSync(resolve(import.meta.dirname, 'tokens.css'), 'utf8')

function brightness(token: string): number {
  const hex = new RegExp(`--${token}: #([0-9a-f]+);`).exec(css)?.[1] ?? ''
  const digits = hex.length === 3 ? hex.replaceAll(/./g, '$&$&') : hex
  const [red = NaN, green = NaN, blue = NaN] = [0, 2, 4].map((at) => {
    const part = parseInt(digits.slice(at, at + 2), 16) / 255
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function contrast(one: string, other: string): number {
  const [dark = NaN, light = NaN] = [brightness(one), brightness(other)].sort((a, b) => a - b)
  return (light + 0.05) / (dark + 0.05)
}

it.each([
  ['text', 'surface'],
  ['text', 'surface-sunken'],
  ['text-soft', 'surface'],
  ['text-soft', 'surface-sunken'],
  ['on-accent', 'accent'],
  ['danger', 'danger-soft'],
  ['danger', 'surface'],
  ['warning', 'warning-soft'],
  ['success', 'success-soft'],
])('%s is readable on %s', (text, ground) => {
  expect(contrast(text, ground)).toBeGreaterThanOrEqual(4.5)
})

it.each([
  ['line-strong', 'surface'],
  ['mark', 'accent'],
  ['focus', 'surface'],
  ['focus', 'surface-sunken'],
])('%s can be made out on %s', (shape, ground) => {
  expect(contrast(shape, ground)).toBeGreaterThanOrEqual(3)
})
