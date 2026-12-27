import { type Floor, floorAt, fromTheTop, type Station } from '@wellspace/api'
import { Button, Dialog, Notice, Segments } from '@wellspace/design'
import { useEffect, useEffectEvent, useState } from 'react'

import { t } from '../words'
import { usePlaceView } from './usePlaceView'

export interface SpotDialogProps {
  /** Address of the place's description. */
  place: string
  floors: readonly Floor[]
  /** What to call a floor. */
  say: (floor: Floor) => string
  /** What the station has so far. */
  start: Pick<Station, 'position' | 'view'>
  onChoose: (spot: Pick<Station, 'position' | 'view'>) => void
  onClose: () => void
}

/** Chooses a spot in the place, together with the view that participants start from. */
export function SpotDialog({ place, floors, say, start, onChoose, onClose }: SpotDialogProps) {
  const [position, setPosition] = useState(start.position ?? null)
  const [floor, setFloor] = useState(floorAt(floors, start.position) ?? floors[0])
  const { attach, loaded, failed } = usePlaceView(place, setPosition)
  const showStart = useEffectEvent(() => {
    if (start.view) loaded?.viewer.show(start.view)
  })
  useEffect(() => {
    showStart()
  }, [loaded])
  useEffect(() => loaded?.viewer.setDraft(position), [loaded, position])
  useEffect(() => loaded?.viewer.setFloor(floor ?? null), [loaded, floor])

  const choose =
    loaded &&
    (() => {
      onChoose({ position, view: loaded.viewer.view() })
    })
  const footer = (
    <Button kind="primary" disabled={!position || !choose} onClick={choose ?? undefined}>
      {t('Use this spot and view')}
    </Button>
  )
  return (
    <Dialog title={t('Where is the station?')} closeLabel={t('Close')} onClose={onClose} footer={footer}>
      <p>{t('Click the spot. Then move and zoom until the view is how people should see it first.')}</p>
      {failed && <Notice kind="error">{t('The place could not be loaded.')}</Notice>}
      <FloorPicker
        {...{ floors, say, floor }}
        onChange={(chosen) => {
          setFloor(chosen)
          // The spot was on the other one.
          setPosition(null)
        }}
      />
      <div ref={attach} className="spot-map" role="application" aria-label={t('Place')} />
    </Dialog>
  )
}

interface FloorPickerProps extends Pick<SpotDialogProps, 'floors' | 'say'> {
  /** Without one, the place has no floors. */
  floor: Floor | undefined
  onChange: (floor: Floor | undefined) => void
}

function FloorPicker({ floors, say, floor, onChange }: FloorPickerProps) {
  if (!floor) return null
  return (
    <Segments
      label={t('Floor')}
      options={fromTheTop(floors).map((entry) => ({ value: entry.key, label: say(entry) }))}
      value={floor.key}
      onChange={(key) => {
        onChange(floors.find((entry) => entry.key === key))
      }}
    />
  )
}
