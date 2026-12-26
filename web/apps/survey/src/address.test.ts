import { expect, it } from 'vitest'

import { readAddress } from './address'

it.each([
  ['/s/heat', { survey: 'heat', station: null, kiosk: false }],
  ['/s/heat/bench/', { survey: 'heat', station: 'bench', kiosk: false }],
  ['/kiosk/heat', { survey: 'heat', station: null, kiosk: true }],
  ['/s/z%C3%BCrich', { survey: 'zürich', station: null, kiosk: false }],
  ['/s', null],
  ['/other/heat', null],
  ['/', null],
  ['/s/50%', null],
])('reads %s', (path, address) => {
  expect(readAddress(path)).toEqual(address)
})
