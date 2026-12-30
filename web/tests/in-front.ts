import { screen, within } from '@testing-library/react'

/** The button in the dialog on top, where several dialogs have one of that name. */
export function inFront(name: string): HTMLElement {
  const button = screen.getAllByRole('button', { name }).at(-1)
  if (!button) throw new Error('unreachable: getAll finds at least one')
  return button
}

/** Only what is in the same row, card or other part of the page as this element. */
export function around(element: HTMLElement, part: 'section' | 'tr' | 'li' | '.build-row') {
  const whole = element.closest<HTMLElement>(part)
  if (!whole) throw new Error(`There is no ${part} around this`)
  return within(whole)
}

/** One of several, counted from 0. */
export function nth<Item>(items: readonly Item[], index: number): Item {
  const item = items[index]
  if (item === undefined) throw new Error(`There are only ${items.length}`)
  return item
}
