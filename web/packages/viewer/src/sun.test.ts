import { expect, it } from 'vitest'

import { sunAt } from './sun'

// The same moments as in server/tests/test_shade.py. The numbers come from the algorithm of the US energy laboratory
// NREL (pvlib 0.13), and the direction of the grid from PROJ.
it.each([
  [2681430, 1249310, '2027-08-10T11:30Z', 58.153, 178.594],
  [2681430, 1249310, '2027-12-21T11:30Z', 19.159, 180.706],
  [2681430, 1249310, '2027-06-21T04:30Z', 7.939, 63.011],
  [2500000, 1118000, '2030-03-20T15:00Z', 26.844, 239.118],
  [2790000, 1170000, '2025-10-05T08:00Z', 23.766, 125.196],
  [2600000, 1200000, '2026-06-21T23:00Z', -19.24, 352.188],
])('[D9] knows where the sun stands at %d, %d on %s', (e, n, moment, height, azimuth) => {
  const sun = sunAt({ e, n }, new Date(moment))
  expect(Math.abs(sun.height - height)).toBeLessThan(0.05)
  expect(Math.abs(sun.azimuth - azimuth)).toBeLessThan(0.05)
})
