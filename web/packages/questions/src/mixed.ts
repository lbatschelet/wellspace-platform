/** The same entries in a random order. Every order is equally likely. */
export function mixed<Item>(items: readonly Item[]): Item[] {
  const left = [...items]
  const found: Item[] = []
  while (left.length > 0) found.push(...left.splice(Math.floor(Math.random() * left.length), 1))
  return found
}
