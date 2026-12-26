export interface ProgressProps {
  /** In words, such as "Question 2 of 4". */
  label: string
  value: number
  max: number
}

export interface LoadingBarProps {
  /** In words, what one waits for. */
  label: string
  /** How much is there, from 0 to 1. */
  part: number
}

/** For a wait whose end can be told. Stands on the project's colour. */
export function LoadingBar({ label, part }: LoadingBarProps) {
  return (
    <div className="ws-loading">
      <span aria-hidden>{label}</span>
      <div
        className="ws-loading-track"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuenow={Math.round(part * 100)}
        aria-valuemax={100}
      >
        <div style={{ width: `${part * 100}%` }} />
      </div>
    </div>
  )
}

export function Progress({ label, value, max }: ProgressProps) {
  return (
    <div className="ws-progress">
      <span>{label}</span>
      <div
        className="ws-progress-steps"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuenow={value}
        aria-valuemax={max}
      >
        {Array.from({ length: max }, (_, step) => (
          <span key={step} data-done={step < value} />
        ))}
      </div>
    </div>
  )
}
