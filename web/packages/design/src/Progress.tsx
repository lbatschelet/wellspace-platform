export interface ProgressProps {
  /** In words, such as "Question 2 of 4". */
  label: string
  value: number
  max: number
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
