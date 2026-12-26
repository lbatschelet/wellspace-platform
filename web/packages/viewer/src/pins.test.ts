import { Vector3 } from 'three'
import { expect, it, vi } from 'vitest'

import { averageColor, cluster, Pins } from './pins'
import { Rig } from './rig'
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

it('fades a pin only while all of its answers are on their way', () => {
  const rig = new Rig()
  rig.resize({ x: 400, y: 700 })
  rig.look(new Vector3(0, 0, 0), 100, 0)
  const pins = new Pins(rig, toScene, vi.fn())
  const waits = () => pins.layer.querySelector('.viewer-pin')?.classList.contains('viewer-pin-waiting')
  pins.setMarkers([{ ...marker('a', 1), waiting: true }, marker('b', 1)])
  pins.update()
  expect(waits()).toBe(false)
  pins.setMarkers([{ ...marker('a', 1), waiting: true }])
  pins.setDraft(new Vector3(0, -10_000, 0))
  pins.update()
  expect(waits()).toBe(true)
  // Behind the camera it is not drawn.
  expect(pins.layer.querySelector<HTMLElement>('.viewer-draft')?.style.visibility).toBe('hidden')
})
