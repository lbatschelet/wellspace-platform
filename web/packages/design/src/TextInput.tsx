import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'

import { Icon } from './Icon'

interface Labelled {
  'aria-label': string
}

export function TextInput(props: InputHTMLAttributes<HTMLInputElement> & Labelled) {
  return <input type="text" {...props} className="ws-input" />
}

export function SearchInput(props: InputHTMLAttributes<HTMLInputElement> & Labelled) {
  return (
    <div className="ws-search">
      <Icon name="search" />
      <input {...props} type="search" className="ws-input" />
    </div>
  )
}

export function TextArea(props: TextareaHTMLAttributes<HTMLTextAreaElement> & Labelled) {
  return <textarea rows={3} {...props} className="ws-input" />
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement> & Labelled) {
  return (
    <div className="ws-select">
      <select {...props} className="ws-input" />
      <Icon name="chevronDown" />
    </div>
  )
}
