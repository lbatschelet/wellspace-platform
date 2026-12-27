import type { StudioSurvey, Submission } from '@wellspace/api'
import { IconButton } from '@wellspace/design'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'

import { formatTime } from '../ui/parts'
import { t } from '../words'
import { SPOT_MAP, SpotMap } from './SpotMap'

/** With its edge and the line below the map. */
const BOX = { width: SPOT_MAP.width + 24, height: SPOT_MAP.height + 60 }
const EDGE = 8

interface SpotButtonProps {
  item: Submission
  survey: StudioSurvey
}

interface Popup {
  /** Stays when the mouse goes elsewhere. */
  pinned: boolean
  style: { left: number; top: number; width: number }
}

/** Shows where an answer was given: while the mouse is on it, or until the next click once it was clicked. */
export function SpotButton({ item, survey }: SpotButtonProps) {
  const [popup, setPopup] = useState<Popup | null>(null)
  useEffect(() => (popup ? onLeaving(item.id, setPopup) : undefined), [popup, item.id])
  return (
    <span
      data-spot={item.id}
      // The popup counts as inside, so the mouse can move onto it.
      onPointerEnter={({ pointerType, currentTarget }) => {
        if (pointerType === 'mouse') setPopup(popup ?? { pinned: false, style: beside(currentTarget) })
      }}
      onPointerLeave={() => {
        setPopup((now) => (now?.pinned ? now : null))
      }}
    >
      <IconButton
        icon="pin"
        size="small"
        kind="quiet"
        label={t('Show where the answer of {time} was given', { time: formatTime(item.created_at) })}
        aria-expanded={popup !== null}
        onClick={({ currentTarget }) => {
          setPopup(popup?.pinned ? null : { pinned: true, style: beside(currentTarget) })
        }}
      />
      {popup &&
        createPortal(
          <div data-spot={item.id} className="answer-popup" style={popup.style}>
            <SpotMap item={item} survey={survey} />
          </div>,
          document.body,
        )}
    </span>
  )
}

/** Closes an open popup with Escape, with a press elsewhere, and when the table or the page moves away from it. */
function onLeaving(spot: string, setPopup: (popup: null) => void): () => void {
  const until = new AbortController()
  const { signal } = until
  const close = () => {
    setPopup(null)
  }
  const onKey = ({ key }: KeyboardEvent) => {
    if (key === 'Escape') close()
  }
  const onPress = ({ target }: Event) => {
    if (!(target as Element).closest(`[data-spot="${spot}"]`)) close()
  }
  document.addEventListener('keydown', onKey, { signal })
  document.addEventListener('pointerdown', onPress, { signal })
  document.addEventListener('scroll', close, { signal, capture: true })
  return () => {
    until.abort()
  }
}

/** Below the button, or above it where there is no room, and never over the edge of the window. */
function beside(element: Element): Popup['style'] {
  const { left, top, bottom } = element.getBoundingClientRect()
  return {
    width: BOX.width,
    left: Math.max(EDGE, Math.min(left, window.innerWidth - BOX.width - EDGE)),
    top: bottom + BOX.height > window.innerHeight ? Math.max(EDGE, top - BOX.height) : bottom,
  }
}
