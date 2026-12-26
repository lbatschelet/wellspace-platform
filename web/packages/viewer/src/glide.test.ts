import { Vector3 } from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { Glide } from './glide'
import { Rig } from './rig'

const spot = new Vector3(30, 20, 5)
const draw = vi.fn()
let rig: Rig
let glide: Glide

function wants(motion: boolean) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: query === '(prefers-reduced-motion: reduce)' && !motion,
  }))
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  vi.advanceTimersByTime(5000)
  draw.mockClear()
  wants(true)
  rig = new Rig()
  rig.resize({ x: 400, y: 800 })
  rig.look(new Vector3(0, 0, 0), 480, 1)
  glide = new Glide(rig, draw)
})
afterEach(() => {
  vi.useRealTimers()
})

it('takes the camera close to a spot, first slowly, without turning it', () => {
  glide.closeTo(spot, false)
  expect(rig.distance).toBe(480)
  vi.advanceTimersByTime(300)
  expect(rig.distance).toBeGreaterThan(200)
  expect(rig.distance).toBeLessThan(280)
  expect(rig.target.x).toBeGreaterThan(12)
  expect(rig.target.x).toBeLessThan(18)
  vi.advanceTimersByTime(400)
  expect(rig.distance).toBeCloseTo(120)
  expect(rig.target.distanceTo(spot)).toBeLessThan(0.001)
  expect(rig.bearing).toBe(1)
  const pictures = draw.mock.calls.length
  vi.advanceTimersByTime(400)
  expect(draw).toHaveBeenCalledTimes(pictures)
})

it('is there at once for people who want no motion', () => {
  wants(false)
  glide.closeTo(spot, false)
  expect(rig.distance).toBeCloseTo(120)
  expect(draw).toHaveBeenCalledOnce()
})

it('never moves away from a spot that is close already', () => {
  wants(false)
  rig.look(new Vector3(0, 0, 0), 40, 0)
  glide.closeTo(spot, false)
  expect(rig.distance).toBeCloseTo(40)
})

it.each([0, 1, Math.PI / 2, 4])('keeps a spot above a sheet from below, seen towards %f', (bearing) => {
  wants(false)
  rig.look(new Vector3(0, 0, 0), 120, bearing)
  glide.closeTo(spot, true)
  const seen = rig.project(spot)
  expect(seen?.x).toBeCloseTo(200)
  expect(seen?.y).toBeGreaterThan(100)
  expect(seen?.y).toBeLessThan(170)
})

it.each([
  { x: 800, y: 400 },
  { x: 400, y: 400 },
])('keeps a spot in the middle of a screen where the sheet lies beside it: $x by $y', (size) => {
  wants(false)
  rig.resize(size)
  glide.closeTo(spot, true)
  expect(rig.project(spot)?.y).toBeCloseTo(200)
})

it('stops where it is, and starts over for another spot', () => {
  glide.closeTo(spot, false)
  vi.advanceTimersByTime(200)
  glide.stop()
  const { distance } = rig
  vi.advanceTimersByTime(600)
  expect(rig.distance).toBe(distance)
  glide.closeTo(spot, false)
  glide.closeTo(new Vector3(0, 0, 0), false)
  vi.advanceTimersByTime(700)
  expect(rig.target.length()).toBeLessThan(0.001)
  glide.closeTo(spot, false)
  vi.advanceTimersByTime(100)
  glide.closeTo(new Vector3(0, 0, 0), false)
  glide.stop()
  const pictures = draw.mock.calls.length
  vi.advanceTimersByTime(700)
  expect(draw).toHaveBeenCalledTimes(pictures)
})
