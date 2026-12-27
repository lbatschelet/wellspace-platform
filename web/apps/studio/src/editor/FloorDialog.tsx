import type { Floor } from '@wellspace/api'
import { Button, Dialog, Field, Notice, Slider } from '@wellspace/design'
import { NumberField } from '@wellspace/questions/editors'
import type { Place } from '@wellspace/viewer'
import { useEffect, useState } from 'react'

import { t } from '../words'
import { hasHeights } from './document'
import { usePlaceView } from './usePlaceView'

type Heights = Pick<Floor, 'lowest' | 'highest'>

export interface FloorDialogProps {
  /** Address of the place's description. */
  place: string
  name: string
  start: Heights
  onChoose: (heights: Heights) => void
  onClose: () => void
}

const inDecimetres = (height: number) => Math.round(height * 10) / 10

/** A floor without heights begins with the whole building. */
function firstHeights(place: Place | undefined, start: Heights): Heights {
  if (!place || hasHeights(start)) return start
  const { min, max } = place.extent
  return { lowest: inDecimetres(min.h), highest: inDecimetres(max.h) }
}

/** Measures a floor in the place itself, which is cut open just as participants will see it. */
export function FloorDialog({ place: address, name, start, onChoose, onClose }: FloorDialogProps) {
  const [changed, setChanged] = useState<Partial<Heights>>({})
  const change = (changes: Partial<Heights>) => {
    setChanged((before) => ({ ...before, ...changes }))
  }
  const { attach, loaded, failed } = usePlaceView(address, ({ h }) => {
    change({ lowest: inDecimetres(h) })
  })
  const { lowest, highest } = { ...firstHeights(loaded?.place, start), ...changed }
  useEffect(() => loaded?.viewer.setFloor({ lowest, highest }), [loaded, lowest, highest])
  const footer = (
    <Button
      kind="primary"
      disabled={!hasHeights({ lowest, highest })}
      onClick={() => {
        onChoose({ lowest, highest })
      }}
    >
      {t('Use these heights')}
    </Button>
  )
  return (
    <Dialog title={name} closeLabel={t('Close')} onClose={onClose} footer={footer}>
      <p>{t('First cut the building open just below the ceiling. Then click the floor people stand on.')}</p>
      {failed && <Notice kind="error">{t('The place could not be loaded.')}</Notice>}
      <div ref={attach} className="spot-map" role="application" aria-label={t('Place')} />
      {loaded && <HeightFields {...{ lowest, highest, change }} extent={loaded.place.extent} />}
    </Dialog>
  )
}

interface HeightFieldsProps extends Heights {
  extent: Place['extent']
  change: (changes: Partial<Heights>) => void
}

function HeightFields({ lowest, highest, extent, change }: HeightFieldsProps) {
  const [bottom, top] = [Math.floor(extent.min.h), Math.ceil(extent.max.h)]
  const cut = (height: number) => {
    change({ highest: height })
  }
  return (
    <>
      <Field label={t('Cut open')}>
        <Slider
          label={t('Cut open')}
          min={bottom}
          max={top}
          step={0.1}
          value={highest}
          onChange={cut}
          low={`${bottom} m`}
          high={`${top} m`}
        />
      </Field>
      <div className="row">
        <NumberField
          label={t('Floor, metres above sea level')}
          step={0.1}
          value={lowest}
          onChange={(height) => {
            change({ lowest: height })
          }}
        />
        <NumberField
          label={t('Cut open at, metres above sea level')}
          step={0.1}
          value={highest}
          onChange={cut}
        />
      </div>
    </>
  )
}
