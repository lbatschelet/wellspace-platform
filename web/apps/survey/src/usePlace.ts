import type { Survey } from '@wellspace/api'
import type {
  CreateViewer,
  Floor,
  Marker,
  Place,
  PlaceViewer,
  Position,
  ViewerEvents,
} from '@wellspace/viewer'
import { useEffect, useEffectEvent, useRef, useState } from 'react'

export interface Shown {
  markers: readonly Marker[]
  draft: Position | null
  /** A spot to come close to. Null leaves the view alone, unless the spot had to make room for a sheet. */
  closeUp: { spot: Position; coveredBelow: boolean } | null
  placing: boolean
  floor: Floor | null
}

export interface PlaceState {
  /** For the element that holds the view. */
  attach: (element: HTMLDivElement | null) => void
  /** Null while loading. */
  place: Place | null
  failed: boolean
  /** How much of the place has arrived, from 0 to 1. */
  progress: number
  /** Back to where the visit began. */
  showStart: () => void
}

function startView(survey: Survey, station: string | null, place: Place) {
  const spot = survey.stations.find((entry) => entry.key === station)
  if (spot?.view) return spot.view
  return spot?.position ? { ...place.start_view, target: spot.position } : place.start_view
}

/** Connects the 3D view, which draws by itself, with what the app wants it to show. */
export function usePlace(
  createViewer: CreateViewer,
  survey: Survey,
  station: string | null,
  shown: Shown,
  events: Required<Omit<ViewerEvents, 'onProgress'>>,
): PlaceState {
  const [element, attach] = useState<HTMLDivElement | null>(null)
  const viewer = useRef<PlaceViewer | null>(null)
  const [loaded, setLoaded] = useState<{ place: Place; showStart: () => void } | null>(null)
  const place = loaded?.place ?? null
  const [failed, setFailed] = useState(false)
  const [progress, setProgress] = useState(0)
  const onPlace = useEffectEvent((position: Position) => {
    events.onPlace(position)
  })
  const onOutside = useEffectEvent(() => {
    events.onOutside()
  })
  const onMarker = useEffectEvent((id: string) => {
    events.onMarker(id)
  })

  useEffect(() => {
    if (!element) return
    const current = createViewer(element, { onPlace, onOutside, onMarker, onProgress: setProgress })
    viewer.current = current
    let left = false
    current.load(survey.place).then(
      (place) => {
        if (left) return
        const showStart = () => {
          current.show(startView(survey, station, place))
        }
        showStart()
        setLoaded({ place, showStart })
      },
      () => {
        if (!left) setFailed(true)
      },
    )
    return () => {
      left = true
      viewer.current = null
      current.dispose()
    }
  }, [createViewer, element, survey, station])

  useEffect(() => viewer.current?.setMarkers(shown.markers), [shown.markers, place, element])
  useEffect(() => viewer.current?.setDraft(shown.draft), [shown.draft, element])
  const { closeUp } = shown
  const besideSheet = useRef<Position | null>(null)
  const onCloseUp = useEffectEvent(() => {
    // Back to the middle once the sheet is gone. Near the upper edge, what is written there would hide it.
    const { spot, coveredBelow } = closeUp ?? { spot: besideSheet.current, coveredBelow: false }
    besideSheet.current = coveredBelow ? spot : null
    if (spot) viewer.current?.focus(spot, coveredBelow)
  })
  // Not again when the spot is moved: the view stays still while one looks for the exact place.
  useEffect(() => {
    onCloseUp()
  }, [closeUp?.coveredBelow])
  useEffect(() => viewer.current?.setPlacing(shown.placing), [shown.placing, element])
  useEffect(() => viewer.current?.setFloor(shown.floor), [shown.floor, place, element])

  return {
    attach,
    place,
    failed,
    progress,
    showStart: () => loaded?.showStart(),
  }
}
