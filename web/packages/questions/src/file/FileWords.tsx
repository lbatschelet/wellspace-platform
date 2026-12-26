import { TextArea } from '@wellspace/design'

interface FileWordsProps {
  /** Its name, where the question alone does not say what to write. */
  label: string
  placeholder?: string | undefined
  maxLength: number
  value: string
  onChange: (words: string) => void
}

/** Words beside a file, or instead of it. */
export function FileWords({ label, onChange, ...rest }: FileWordsProps) {
  return (
    <TextArea
      aria-label={label}
      onChange={(event) => {
        onChange(event.target.value)
      }}
      {...rest}
    />
  )
}
