import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { setStudioLanguage } from '@wellspace/words'
import { beforeEach, describe, expect, it } from 'vitest'

import { messageOf } from '../ui/useAction'
import { A_TO_M } from './german-a-m'
import { N_TO_R } from './german-n-z'
import { S_TO_Z } from './german-s-z'
import { WITH_VALUES } from './german-values'
import { actionName, explain, t } from '.'

const REPOSITORY = join(import.meta.dirname, '../../../../..')
const STUDIO = join(import.meta.dirname, '..')

/** Every file with this ending below a folder, as one long text. */
function source(folder: string, ending: string): string {
  return readdirSync(folder, { recursive: true, encoding: 'utf8' })
    .filter((name) => name.endsWith(ending) && !name.includes('words'))
    .map((name) => readFileSync(join(folder, name), 'utf8'))
    .join('\n')
}

beforeEach(() => {
  setStudioLanguage('de')
})

it('says a text in German or English', () => {
  expect(t('{count} chosen', { count: 3 })).toBe('3 ausgewählt')
  setStudioLanguage('en')
  expect(t('{count} chosen', { count: 3 })).toBe('3 chosen')
})

describe('the German texts', () => {
  const entries = Object.entries({ ...A_TO_M, ...N_TO_R, ...S_TO_Z, ...WITH_VALUES })

  it('stand in the file of their first letter', () => {
    const letters = (words: object) => [...new Set(Object.keys(words).map((text) => text.charAt(0)))].join('')
    expect(letters(A_TO_M)).toMatch(/^[A-M]+$/i)
    expect(letters(N_TO_R)).toMatch(/^[N-R]+$/i)
    expect(letters(S_TO_Z)).toMatch(/^[S-Z]+$/i)
    expect(letters(WITH_VALUES)).toMatch(/^[^A-Z]+$/i)
  })

  it('are all used', () => {
    const code = source(STUDIO, '.ts') + source(STUDIO, '.tsx')
    const unused = entries.filter(([english]) => !code.includes(`'${english}'`)).map(([english]) => english)
    expect(unused).toEqual([])
  })

  it('keep the same gaps', () => {
    const gaps = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const [english, german] of entries) expect(gaps(german), english).toEqual(gaps(english))
  })

  it('follow Swiss spelling', () => {
    expect(entries.map(([, german]) => german).join('')).not.toMatch(/[ß“”]/)
  })
})

describe('what the server says', () => {
  const python = source(join(REPOSITORY, 'server/src'), '.py') + source(join(REPOSITORY, 'worker/src'), '.py')
  const found = python.matchAll(/(?:Problem|refuse|Refused|Failed|_fail)\((?:version, )?\s*"([a-z_]+)"/g)
  const codes = [...new Set([...found].map(([, code]) => code ?? ''))]

  it('has a German text for every problem', () => {
    expect(codes.length).toBeGreaterThan(50)
    expect(codes.filter((code) => explain({ code, message: 'English' }) === 'English')).toEqual([])
  })

  it('keeps the names and numbers', () => {
    const type = { code: 'type_changed', message: '“mood” was already published as another type.' }
    expect(explain(type)).toMatch(/^«mood» wurde schon als andere Art veröffentlicht/)
    const area = { code: 'area_too_large', message: 'The area is 950 m long. At most 800 m is possible.' }
    expect(explain(area)).toMatch(/950 m lang.*höchstens 800 m/)
  })

  it('shows a new problem in English rather than not at all', () => {
    expect(explain({ code: 'brand_new', message: 'Something new.' })).toBe('Something new.')
  })

  it('has a German name for every recorded action', () => {
    const actions = [...python.matchAll(/record\([^"\n]*"([a-z]+\.[a-z_]+)"/g)].map(
      ([, action]) => action ?? '',
    )
    expect(actions.length).toBeGreaterThan(10)
    const english = (action: string) => action.charAt(0).toUpperCase() + action.slice(1).replace(/[._]/, ' ')
    expect(actions.filter((action) => actionName(action) === english(action))).toEqual([])
  })
})

it('says something also about what it does not know', () => {
  expect(actionName('made.up')).toBe('Made up')
  expect(messageOf('nothing an error looks like')).toBe('Etwas ist schiefgegangen.')
  expect(messageOf(new Error('Broken'))).toBe('Broken')
})
