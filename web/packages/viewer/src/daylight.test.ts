import { Box3, Group, Vector3, type WebGLRenderer } from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { Daylight } from './daylight'
import { sunAt } from './sun'

const SPOT = { e: 2_681_350, n: 1_249_430, h: 402 }
const PLACE = new Box3(new Vector3(-50, -50, 0), new Vector3(50, 50, 20))
const onChange = vi.fn()
let daylight: Daylight

function open(moment: string): void {
  vi.setSystemTime(moment)
  const renderer = { setRenderTarget: vi.fn(), render: vi.fn() } as unknown as WebGLRenderer
  daylight = new Daylight(renderer, PLACE, SPOT, onChange)
  daylight.cast(new Group())
}
const sunny = () => daylight.uniforms.uSunny.value

beforeEach(() => {
  vi.useFakeTimers()
  onChange.mockClear()
})
afterEach(() => {
  daylight.dispose()
  vi.useRealTimers()
})

it('[D9] draws shadows for this moment, and moves them with the sun', () => {
  open('2027-12-21T11:30Z')
  expect(sunny()).toBe(true)
  expect(onChange).toHaveBeenCalledTimes(1)
  const before = daylight.uniforms.uToSun.value.clone()
  vi.advanceTimersByTime(5 * 60_000)
  expect(onChange).toHaveBeenCalledTimes(2)
  const { height, azimuth } = sunAt(SPOT, new Date())
  const now = daylight.uniforms.uToSun.value
  expect((Math.asin(now.z) * 180) / Math.PI).toBeCloseTo(height, 5)
  expect(((Math.atan2(now.x, now.y) * 180) / Math.PI + 360) % 360).toBeCloseTo(azimuth, 5)
  expect(before.angleTo(now)).toBeGreaterThan(0.01)
})

it.each([
  ['2027-12-21T07:30Z', 'sun just above the horizon'],
  ['2027-06-21T04:38Z', 'sun 9 degrees high'],
  ['2027-06-21T23:00Z', 'night'],
])('[D9] draws none at %s, with the %s', (moment) => {
  open(moment)
  expect(sunAt(SPOT, new Date()).height).toBeLessThan(10)
  expect(sunny()).toBe(false)
})

it('draws them from ten degrees on', () => {
  open('2027-06-21T04:46Z')
  expect(sunAt(SPOT, new Date()).height).toBeLessThan(11)
  expect(sunny()).toBe(true)
})

it('draws none while one storey is shown without its roof', () => {
  open('2027-06-21T11:30Z')
  daylight.setIndoors(true)
  expect(sunny()).toBe(false)
  daylight.setIndoors(false)
  expect(sunny()).toBe(true)
  expect(onChange).toHaveBeenCalledTimes(3)
})

it('stops when the place is closed', () => {
  open('2027-06-21T11:30Z')
  const freed = vi.spyOn(daylight.uniforms.uShade.value, 'dispose')
  daylight.dispose()
  expect(freed).toHaveBeenCalledTimes(1)
  vi.advanceTimersByTime(60 * 60_000)
  expect(onChange).toHaveBeenCalledTimes(1)
})
