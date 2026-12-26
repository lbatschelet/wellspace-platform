import { readFile } from 'node:fs/promises'
import { join } from 'node:path'

import { vi } from 'vitest'

export const SCREEN = { x: 400, y: 700 }

/** What the test browser lacks: a size for elements, pointer capture and a watcher for sizes. */
export function setUpScreen(): void {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn()
      disconnect = vi.fn()
    },
  )
  vi.stubGlobal('matchMedia', () => ({}))
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(SCREEN.x)
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(SCREEN.y)
  Element.prototype.setPointerCapture = vi.fn()
}

/** Serves the folder testdata as if it were on the web, and answers 404 for everything else. */
export function serveTestData(): void {
  vi.stubGlobal('fetch', async (input: string | URL) => {
    const { pathname } = new URL(input, window.location.href)
    try {
      const data = await readFile(join(import.meta.dirname, '../testdata', pathname))
      return new Response(new Uint8Array(data))
    } catch {
      return new Response('', { status: 404 })
    }
  })
}

export function finger(
  element: Element,
  type: 'down' | 'move' | 'up' | 'cancel',
  x: number,
  y: number,
  more: PointerEventInit = {},
): void {
  const event = { pointerId: 1, clientX: x, clientY: y, bubbles: true, ...more }
  element.dispatchEvent(new PointerEvent(`pointer${type}`, event))
}

export function tap(element: Element, x: number, y: number): void {
  finger(element, 'down', x, y)
  finger(element, 'up', x, y)
}
