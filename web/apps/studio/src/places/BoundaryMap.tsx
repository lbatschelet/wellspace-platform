import { Button, IconButton, Tray } from '@wellspace/design'
import { type PointerEvent, useState } from 'react'

import { PlaceSearch } from './PlaceSearch'
import {
  area,
  type Corner,
  metresPerPixel,
  RESOLUTIONS,
  tilesFor,
  toCorner,
  toPixel,
  type Window,
} from './tiles'
import { t } from '../words'

const SIZE = { width: 720, height: 440 }
/** Zurich. */
const START: Window = { e: 2_683_000, n: 1_248_000, level: 6 }
const CLICK_PX = 5

interface Drag {
  /** Which corner is moved, or null for the map itself. */
  corner: number | null
  x: number
  y: number
  from: Window
  moved: boolean
}

export interface BoundaryMapProps {
  boundary: Corner[]
  onChange: (boundary: Corner[]) => void
}

/** Click adds a corner, dragging a corner moves it, dragging elsewhere moves the map. */
function useDrawing({ boundary, onChange }: BoundaryMapProps) {
  const [window, setWindow] = useState(START)
  const [drag, setDrag] = useState<Drag | null>(null)

  const place = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect()
    const scale = SIZE.width / box.width
    return { x: (event.clientX - box.left) * scale, y: (event.clientY - box.top) * scale }
  }
  const start = (event: PointerEvent<SVGSVGElement>) => {
    const corner = event.target instanceof Element ? event.target.getAttribute('data-corner') : null
    event.currentTarget.setPointerCapture(event.pointerId)
    setDrag({ ...place(event), corner: corner === null ? null : Number(corner), from: window, moved: false })
  }
  const move = (event: PointerEvent<SVGSVGElement>) => {
    if (!drag) return
    const { x, y } = place(event)
    if (!drag.moved && Math.hypot(x - drag.x, y - drag.y) < CLICK_PX) return
    setDrag({ ...drag, moved: true })
    if (drag.corner !== null) {
      onChange(
        boundary.map((corner, index) => (index === drag.corner ? toCorner(window, SIZE, x, y) : corner)),
      )
      return
    }
    const metres = metresPerPixel(window)
    setWindow({
      ...drag.from,
      e: drag.from.e - (x - drag.x) * metres,
      n: drag.from.n + (y - drag.y) * metres,
    })
  }
  const end = (event: PointerEvent<SVGSVGElement>) => {
    const { x, y } = place(event)
    if (drag && !drag.moved && drag.corner === null) onChange([...boundary, toCorner(window, SIZE, x, y)])
    setDrag(null)
  }
  const zoom = (by: number) => {
    setWindow({ ...window, level: Math.min(RESOLUTIONS.length - 1, Math.max(0, window.level + by)) })
  }
  const goTo = ([e, n]: Corner) => {
    setWindow({ e, n, level: 9 })
  }
  return { window, zoom, goTo, handlers: { onPointerDown: start, onPointerMove: move, onPointerUp: end } }
}

/** Draws an area on the official map. */
export function BoundaryMap({ boundary, onChange }: BoundaryMapProps) {
  const { window, zoom, goTo, handlers } = useDrawing({ boundary, onChange })
  const points = boundary.map((corner) => toPixel(window, SIZE, corner))
  return (
    <div className="stack">
      <PlaceSearch onFind={goTo} />
      <div className="boundary-map">
        <svg
          viewBox={`0 0 ${SIZE.width} ${SIZE.height}`}
          role="application"
          aria-label={t('Map for drawing the area')}
          {...handlers}
        >
          {tilesFor(window, SIZE).map((tile) => (
            <image key={tile.url} href={tile.url} x={tile.x} y={tile.y} width={256.5} height={256.5} />
          ))}
          <polygon className="boundary-area" points={points.map(({ x, y }) => `${x},${y}`).join(' ')} />
          {points.map(({ x, y }, index) => (
            <circle key={index} className="boundary-corner" cx={x} cy={y} r={8} data-corner={index} />
          ))}
        </svg>
        <div className="boundary-zoom">
          <Tray direction="column">
            <Zoom
              label={t('Closer')}
              sign="+"
              onClick={() => {
                zoom(1)
              }}
            />
            <Zoom
              label={t('Farther')}
              sign="−"
              onClick={() => {
                zoom(-1)
              }}
            />
          </Tray>
        </div>
        <div className="line">
          <small>© swisstopo</small>
          <span>
            {boundary.length < 3
              ? t('Click at least three corners.')
              : `${Math.round(area(boundary)).toLocaleString('de-CH')} m²`}
          </span>
          <IconButton
            icon="arrowLeft"
            size="small"
            label={t('Remove the last corner')}
            disabled={boundary.length === 0}
            onClick={() => {
              onChange(boundary.slice(0, -1))
            }}
          />
        </div>
      </div>
    </div>
  )
}

function Zoom({ label, sign, onClick }: { label: string; sign: string; onClick: () => void }) {
  return (
    <Button kind="quiet" size="small" aria-label={label} onClick={onClick}>
      {sign}
    </Button>
  )
}
