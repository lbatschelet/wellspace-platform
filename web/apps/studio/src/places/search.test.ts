import { expect, test } from 'vitest'

import { readResults } from './search'

test('reads names without their markup, and east before north', () => {
  const attrs = { label: '<i>Quartier</i> <b>Turbinenplatz</b>', x: 1_249_350, y: 2_681_400 }
  expect(readResults({ results: [{ id: 7, attrs }] })).toEqual([
    { id: 7, name: 'Quartier Turbinenplatz', corner: [2_681_400, 1_249_350] },
  ])
})

test('leaves out results without a position', () => {
  expect(readResults({ results: [{ id: 1, attrs: { label: 'Nowhere' } }] })).toEqual([])
  expect(readResults({})).toEqual([])
})
