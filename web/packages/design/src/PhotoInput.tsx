import { useId } from 'react'

import { Button } from './Button'
import { Icon, type IconName } from './Icon'
import { useSource } from './useSource'

export interface PhotoInputProps {
  /** Phones open the camera with one, and the pictures they have with the other. */
  takeLabel: string
  chooseLabel: string
  removeLabel: string
  /** What the picture is, for people who cannot see it. */
  alt: string
  photo: Blob | null
  onPick: (file: File) => void
  onRemove: () => void
}

/** Takes one photo and shows it. */
export function PhotoInput({ photo, alt, removeLabel, onRemove, ...picking }: PhotoInputProps) {
  if (!photo) {
    return (
      <div className="ws-photo-pick">
        <PicturePick icon="camera" label={picking.takeLabel} onPick={picking.onPick} camera />
        <PicturePick icon="image" label={picking.chooseLabel} onPick={picking.onPick} />
      </div>
    )
  }
  return (
    <div className="ws-photo">
      <Picture {...{ photo, alt }} />
      <Button icon="trash" size="small" onClick={onRemove}>
        {removeLabel}
      </Button>
    </div>
  )
}

export interface PicturePickProps {
  icon: IconName
  label: string
  camera?: boolean
  onPick: (file: File) => void
}

/** A button that lets one choose a picture. */
export function PicturePick({ icon, label, camera = false, onPick }: PicturePickProps) {
  const id = useId()
  return (
    <div className="ws-pick">
      <input
        id={id}
        type="file"
        // Named one by one, iPhones turn their own format into JPEG.
        accept="image/jpeg,image/png,image/webp"
        capture={camera ? 'environment' : undefined}
        onChange={(event) => {
          const [file] = event.target.files ?? []
          // Otherwise choosing the same picture again would be no change.
          event.target.value = ''
          if (file) onPick(file)
        }}
      />
      <label htmlFor={id} className="ws-button" data-kind="normal" data-size="normal">
        <Icon name={icon} />
        {label}
      </label>
    </div>
  )
}

function Picture({ photo, alt }: { photo: Blob; alt: string }) {
  return <img ref={useSource(photo)} alt={alt} />
}
