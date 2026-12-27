import { Dialog, Notice } from '@wellspace/design'

import { usePlaceView } from '../editor/usePlaceView'
import { t } from '../words'

interface PlaceDialogProps {
  name: string
  /** Address of the place's description. */
  address: string
  onClose: () => void
}

/** A place as participants will see it. */
export function PlaceDialog({ name, address, onClose }: PlaceDialogProps) {
  const { attach, failed } = usePlaceView(address)
  return (
    <Dialog title={name} closeLabel={t('Close')} onClose={onClose}>
      {failed && <Notice kind="error">{t('The place could not be loaded.')}</Notice>}
      <div ref={attach} className="spot-map" role="application" aria-label={t('Place')} />
    </Dialog>
  )
}
