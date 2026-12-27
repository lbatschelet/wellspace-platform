export interface RankedChoiceProps {
  label: string
  /** 1 is the first. Null while it has no place. */
  place: number | null
  /** What is read out for its place, such as “Place 1”. */
  placeLabel: string
  /** All places are given away, and this one has none. */
  full: boolean
  onTap: () => void
}

/** One of several to put in order by tapping them one after the other. Shows its place. */
export function RankedChoice({ label, place, placeLabel, full, onTap }: RankedChoiceProps) {
  const has = place !== null
  return (
    <button
      type="button"
      className="ws-choice ws-ranked"
      data-checked={has}
      aria-pressed={has}
      disabled={full && !has}
      onClick={onTap}
    >
      <span className="ws-ranked-place" aria-hidden>
        {place}
      </span>
      <span>
        {label} {has && <span className="ws-hidden">{placeLabel}</span>}
      </span>
    </button>
  )
}
