import { Vector3 } from 'three'
import { expect, it } from 'vitest'

import { averageColor, cluster } from './pins'
import type { Marker } from './types'

const marker = (id: string, e: number, h = 0): Marker => ({
  id,
  position: { e, n: 1, h },
  color: '#ff0000',
  label: id,
})
const toScene = ({ position: { e, n, h } }: Marker) => new Vector3(e, n, h)
const ids = (list: Marker[], metresPerPixel: number) =>
  cluster(list, toScene, metresPerPixel).map(({ markers }) => markers.map(({ id }) => id))

it('merges markers that would cover each other, and separates them when one comes closer', () => {
  const list = [marker('a', 1), marker('b', 3), marker('c', 90)]
  expect(ids(list, 0.2)).toEqual([['a', 'b'], ['c']])
  expect(ids(list, 0.02)).toEqual([['a'], ['b'], ['c']])
  expect(cluster(list, toScene, 0.2)[0]?.at.x).toBe(2)
})

it('keeps markers on different floors apart', () => {
  expect(ids([marker('ground', 1, 0), marker('roof', 1, 20)], 0.2)).toHaveLength(2)
})

it('gives merged markers the average colour', () => {
  expect(averageColor(['#ffffff', '#ffffff'])).toBe('#ffffff')
  expect(averageColor(['#ff0000', '#00ff00'])).toMatch(/^#([\da-f]{2})\1(?:00)$/)
})
