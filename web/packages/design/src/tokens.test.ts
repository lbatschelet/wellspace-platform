import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, it } from 'vitest'

import { contrast } from './scheme'

const css = readFileSync(resolve(import.meta.dirname, 'tokens.css'), 'utf8')

function colour(token: string): string {
  return new RegExp(`--${token}: (#[0-9a-f]{6});`).exec(css)?.[1] ?? ''
}

it.each([
  ['text', 'surface'],
  ['text', 'surface-sunken'],
  ['text-soft', 'surface'],
  ['text-soft', 'surface-sunken'],
  ['text', 'fill'],
  ['text-soft', 'fill'],
  ['danger', 'danger-soft'],
  ['danger', 'surface'],
  ['warning', 'warning-soft'],
  ['success', 'success-soft'],
])('%s is readable on %s', (text, ground) => {
  expect(contrast(colour(text), colour(ground))).toBeGreaterThanOrEqual(4.5)
})

it.each([
  ['line-strong', 'surface'],
  ['focus', 'surface'],
  ['focus', 'surface-sunken'],
])('%s can be made out on %s', (shape, ground) => {
  expect(contrast(colour(shape), colour(ground))).toBeGreaterThanOrEqual(3)
})
