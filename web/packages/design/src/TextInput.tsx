import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'

interface Labelled {
  'aria-label': string
}

export function TextInput(props: InputHTMLAttributes<HTMLInputElement> & Labelled) {
  return <input type="text" {...props} className="ws-input" />
}

export function TextArea(props: TextareaHTMLAttributes<HTMLTextAreaElement> & Labelled) {
  return <textarea rows={3} {...props} className="ws-input" />
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement> & Labelled) {
  return <select {...props} className="ws-input" />
}
