import type { ReactNode } from 'react'

export interface PictureChoiceProps {
  /** Choices with the same name belong together. */
  name: string
  checked: boolean
  onChoose: () => void
  src: string
  /** What the picture shows. Always read out, and below the picture if it has a caption. */
  label: string
  caption: boolean
}

/** One of a few pictures to choose from. The picture is never cropped: what is cut off might matter. */
export function PictureChoice({ name, checked, onChoose, src, label, caption }: PictureChoiceProps) {
  return (
    <label className="ws-choice ws-picture" data-checked={checked}>
      <input type="radio" name={name} checked={checked} onChange={onChoose} />
      <img src={src} alt={caption ? '' : label} />
      {caption && <span>{label}</span>}
    </label>
  )
}

/** Sets two pictures below each other, and more of them two by two, so that they stay in sight together. */
export function PictureList({ children }: { children: ReactNode[] }) {
  return (
    <div className="ws-pictures" data-few={children.length <= 2}>
      {children}
    </div>
  )
}
