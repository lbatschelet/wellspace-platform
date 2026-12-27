import { createViewer, type Place, type PlaceViewer, type Position } from '@wellspace/viewer'
import { useEffect, useEffectEvent, useState } from 'react'

export interface PlaceView {
  /** For the element that holds the view. */
  attach: (element: HTMLDivElement | null) => void
  /** Null until the place is there. */
  loaded: { viewer: PlaceViewer; place: Place } | null
  failed: boolean
}

/** Shows a place in 3D. With `onSpot`, spots in it can be clicked. */
export function usePlaceView(address: string, onSpot?: (spot: Position) => void): PlaceView {
  const [element, attach] = useState<HTMLDivElement | null>(null)
  const [loaded, setLoaded] = useState<PlaceView['loaded']>(null)
  const [failed, setFailed] = useState(false)
  const onPlace = useEffectEvent((spot: Position) => {
    onSpot?.(spot)
  })
  const placing = onSpot !== undefined
  useEffect(() => {
    if (!element) return
    const viewer = createViewer(element, { onPlace })
    viewer.setPlacing(placing)
    viewer.load(address).then(
      (place) => {
        setLoaded({ viewer, place })
      },
      () => {
        setFailed(true)
      },
    )
    return () => {
      viewer.dispose()
    }
  }, [element, address, placing])
  return { attach, loaded, failed }
}
