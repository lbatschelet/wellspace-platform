import type { Station } from '@wellspace/api'
import { Button, Dialog, Notice } from '@wellspace/design'
import { createViewer, type PlaceViewer, type Position } from '@wellspace/viewer'
import { useEffect, useRef, useState } from 'react'
import { t } from '../words'

export interface SpotDialogProps {
  /** Address of the place's description. */
  place: string
  start: Position | null
  onChoose: (spot: Pick<Station, 'position' | 'view'>) => void
  onClose: () => void
}

/** Chooses a spot in the place, together with the view that participants start from. */
export function SpotDialog({ place, start, onChoose, onClose }: SpotDialogProps) {
  const [element, setElement] = useState<HTMLDivElement | null>(null)
  const [position, setPosition] = useState(start)
  const [failed, setFailed] = useState(false)
  const viewer = useRef<PlaceViewer | null>(null)
  useEffect(() => {
    if (!element) return
    const current = createViewer(element, { onPlace: setPosition })
    viewer.current = current
    current.setPlacing(true)
    current.load(place).catch(() => {
      setFailed(true)
    })
    return () => {
      current.dispose()
    }
  }, [element, place])
  useEffect(() => viewer.current?.setDraft(position), [position, element])

  const footer = (
    <Button
      kind="primary"
      disabled={!position}
      onClick={() => {
        onChoose({ position, view: viewer.current?.view() ?? null })
      }}
    >
      {t('Use this spot and view')}
    </Button>
  )
  return (
    <Dialog title={t('Where is the station?')} closeLabel={t('Close')} onClose={onClose} footer={footer}>
      <p>{t('Click the spot. Then move and zoom until the view is how people should see it first.')}</p>
      {failed && <Notice kind="error">{t('The place could not be loaded.')}</Notice>}
      <div ref={setElement} className="spot-map" role="application" aria-label={t('Place')} />
    </Dialog>
  )
}
