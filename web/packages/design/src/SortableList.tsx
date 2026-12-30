import { type KeyboardEvent, type ReactNode, useEffect, useState } from 'react'

import { Icon } from './Icon'

interface SortableItem {
  id: string
  content: ReactNode
  /** Read out for the handle, such as "Move Shade, 2 of 5". */
  moveLabel: string
}

export interface SortableListProps {
  items: readonly SortableItem[]
  onMove: (from: number, to: number) => void
  /** Shows the order, and keeps it. */
  disabled?: boolean
}

/** The row whose middle is closest to a height on the screen. */
function rowAt(list: HTMLElement, y: number): number {
  const distances = Array.from(list.children, (row) => {
    const box = row.getBoundingClientRect()
    return Math.abs(box.top + box.height / 2 - y)
  })
  return distances.indexOf(Math.min(...distances))
}

/** Puts things in order: drag the handle, or focus it and press the arrow keys. */
export function SortableList({ items, onMove, disabled = false }: SortableListProps) {
  const [list, setList] = useState<HTMLUListElement | null>(null)
  const [dragged, setDragged] = useState<string | null>(null)

  useEffect(() => {
    if (dragged === null || list === null) return
    // On the window, because the row itself moves in the page while it is dragged.
    const drag = (event: PointerEvent) => {
      const from = items.findIndex((item) => item.id === dragged)
      const to = rowAt(list, event.clientY)
      if (from >= 0 && from !== to) onMove(from, to)
    }
    const drop = () => {
      setDragged(null)
    }
    window.addEventListener('pointermove', drag)
    window.addEventListener('pointerup', drop)
    window.addEventListener('pointercancel', drop)
    return () => {
      window.removeEventListener('pointermove', drag)
      window.removeEventListener('pointerup', drop)
      window.removeEventListener('pointercancel', drop)
    }
  }, [dragged, items, list, onMove])

  const moveWithKeys = (event: KeyboardEvent<HTMLButtonElement>, from: number) => {
    const to = from + ({ ArrowUp: -1, ArrowDown: 1 }[event.key] ?? 0)
    if (to === from) return
    event.preventDefault()
    if (to < 0 || to >= items.length) return
    onMove(from, to)
    // Moving a row in the page can take the focus away from it.
    const handle = event.currentTarget
    requestAnimationFrame(() => {
      handle.focus()
    })
  }

  return (
    <ul ref={setList} className="ws-sortable">
      {items.map((item, index) => (
        <li key={item.id} data-dragging={item.id === dragged}>
          <button
            type="button"
            className="ws-sortable-handle"
            disabled={disabled}
            aria-label={item.moveLabel}
            onPointerDown={() => {
              setDragged(item.id)
            }}
            onKeyDown={(event) => {
              moveWithKeys(event, index)
            }}
          >
            <Icon name="drag" />
          </button>
          <div className="ws-sortable-content">{item.content}</div>
        </li>
      ))}
    </ul>
  )
}
