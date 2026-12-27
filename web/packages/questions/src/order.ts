import type { Option } from '@wellspace/api'

/** The same entries in a random order. Every order is equally likely. */
function mixed<Item>(items: readonly Item[]): Item[] {
  const left = [...items]
  const found: Item[] = []
  while (left.length > 0) found.push(...left.splice(Math.floor(Math.random() * left.length), 1))
  return found
}

export const offered = <Part extends Option>(options: readonly Part[]): Part[] =>
  options.filter((option) => !option.retired)

/** The order for one person, or null if everybody sees the parts as they stand in the question. */
export function drawOrder(options: readonly Option[], random: boolean): string[] | null {
  return random ? mixed(offered(options).map(({ key }) => key)) : null
}

/** What is offered, as it is shown. In the studio some may be newer than the order: they come last. */
export function inOrder<Part extends Option>(options: readonly Part[], order: string[] | null): Part[] {
  if (!order) return offered(options)
  const place = ({ key }: Option) => (order.includes(key) ? order.indexOf(key) : order.length)
  return offered(options).sort((one, other) => place(one) - place(other))
}
