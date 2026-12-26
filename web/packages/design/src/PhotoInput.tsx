import { useCallback, useId } from 'react'

import { Button } from './Button'
import { Icon, type IconName } from './Icon'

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
        <Pick icon="camera" label={picking.takeLabel} onPick={picking.onPick} camera />
        <Pick icon="image" label={picking.chooseLabel} onPick={picking.onPick} />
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

interface PickProps {
  icon: IconName
  label: string
  camera?: boolean
  onPick: (file: File) => void
}

function Pick({ icon, label, camera = false, onPick }: PickProps) {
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
  const show = useCallback(
    (image: HTMLImageElement) => {
      image.src = URL.createObjectURL(photo)
      return () => {
        URL.revokeObjectURL(image.src)
      }
    },
    [photo],
  )
  return <img ref={show} alt={alt} />
}
