import { ICON_PATHS } from './icons'

export type IconName = keyof typeof ICON_PATHS

/** Decoration only: whatever it stands next to must say the same in words. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="ws-icon" viewBox="0 0 256 256" fill="currentColor" aria-hidden>
      <path d={ICON_PATHS[name]} />
    </svg>
  )
}
