import { Vector2, Vector3 } from 'three'
import { beforeEach, expect, it, vi } from 'vitest'

import { Gestures } from './gestures'
import { Rig } from './rig'
import { finger, setUpScreen, tap } from './testing'

const events = { onChange: vi.fn(), onTap: vi.fn() }
let element: HTMLElement
let rig: Rig
let gestures: Gestures

beforeEach(() => {
  vi.clearAllMocks()
  setUpScreen()
  element = document.createElement('canvas')
  rig = new Rig()
  rig.limit(new Vector2(-500, -500), new Vector2(500, 500))
  rig.resize({ x: 400, y: 700 })
  rig.look(new Vector3(), 100, 0)
  gestures = new Gestures(element, rig, events)
})

it('does nothing while a mouse only passes over it', () => {
  finger(element, 'move', 200, 400)
  expect(events.onChange).not.toHaveBeenCalled()
})

it('moves the map with one finger, and does not take that for a tap', () => {
  finger(element, 'down', 200, 300)
  finger(element, 'move', 200, 400)
  finger(element, 'up', 200, 400)
  expect(rig.target.y).toBeGreaterThan(5)
  expect(events.onChange).toHaveBeenCalled()
  expect(events.onTap).not.toHaveBeenCalled()
})

it('takes a slightly unsteady finger for a tap', () => {
  finger(element, 'down', 200, 300)
  finger(element, 'move', 203, 302)
  finger(element, 'up', 203, 302)
  expect(events.onTap).toHaveBeenCalledWith({ x: 200, y: 300 }, 1)
  expect(rig.target.length()).toBe(0)
})

it('tells a double tap from two single taps', () => {
  tap(element, 200, 300)
  tap(element, 205, 300)
  tap(element, 205, 300)
  expect(events.onTap.mock.calls.map(([, taps]) => taps as number)).toEqual([1, 2, 1])
  tap(element, 20, 20)
  expect(events.onTap).toHaveBeenLastCalledWith({ x: 20, y: 20 }, 1)
})

it('comes closer when two fingers move apart, and turns with them', () => {
  finger(element, 'down', 150, 350, { pointerId: 1 })
  finger(element, 'down', 250, 350, { pointerId: 2 })
  finger(element, 'move', 350, 350, { pointerId: 2 })
  expect(rig.distance).toBeCloseTo(50)
  expect(rig.bearing).toBeCloseTo(0)
  finger(element, 'move', 150, 550, { pointerId: 2 })
  expect(Math.abs(rig.bearing)).toBeCloseTo(Math.PI / 2)
  finger(element, 'up', 150, 550, { pointerId: 2 })
  finger(element, 'cancel', 150, 350, { pointerId: 1 })
  expect(events.onTap).not.toHaveBeenCalled()
})

it('zooms with the wheel, and turns with the right mouse button', () => {
  element.dispatchEvent(new WheelEvent('wheel', { deltaY: -300, clientX: 200, clientY: 350 }))
  expect(rig.distance).toBeLessThan(100)
  finger(element, 'down', 200, 300, { button: 2 })
  finger(element, 'move', 300, 300)
  expect(rig.bearing).toBeGreaterThan(0.3)
})

it('works with a keyboard alone', () => {
  const press = (key: string) => element.dispatchEvent(new KeyboardEvent('keydown', { key }))
  press('ArrowRight')
  expect(rig.target.x).toBeGreaterThan(1)
  press('ArrowLeft')
  expect(rig.target.x).toBeCloseTo(0)
  press('ArrowUp')
  expect(rig.target.y).toBeGreaterThan(1)
  press('ArrowDown')
  press('+')
  expect(rig.distance).toBeCloseTo(80)
  press('-')
  expect(rig.distance).toBeCloseTo(100)
  press(']')
  expect(rig.bearing).toBeGreaterThan(0)
  press('[')
  expect(rig.bearing).toBeCloseTo(0)
  events.onChange.mockClear()
  press('a')
  expect(events.onChange).not.toHaveBeenCalled()
})

it('lets go of everything when it is closed', () => {
  gestures.dispose()
  tap(element, 200, 300)
  element.dispatchEvent(new WheelEvent('wheel', { deltaY: -300 }))
  expect(events.onTap).not.toHaveBeenCalled()
  expect(events.onChange).not.toHaveBeenCalled()
})

it('keeps the menu of the right mouse button away, since that button turns the map', () => {
  const menu = new MouseEvent('contextmenu', { cancelable: true })
  element.dispatchEvent(menu)
  expect(menu.defaultPrevented).toBe(true)
})
