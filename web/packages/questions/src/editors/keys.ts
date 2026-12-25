/** Turns a name into a key for addresses and column names: “Wie geht’s?” becomes “wie-gehts”. */
export function toKey(name: string, taken: readonly string[]): string {
  const plain = name
    .toLowerCase()
    .replaceAll('ä', 'ae')
    .replaceAll('ö', 'oe')
    .replaceAll('ü', 'ue')
    .replaceAll('ß', 'ss')
    .normalize('NFD')
    .replaceAll(/[\u0300-\u036f'’]/g, '')
    .replaceAll(/[^a-z0-9]+/g, '-')
    .replaceAll(/^-+|-+$/g, '')
    .slice(0, 40)
    .replace(/-+$/, '')
  const start = plain || 'x'
  if (!taken.includes(start)) return start
  let number = 2
  while (taken.includes(`${start}-${number}`)) number++
  return `${start}-${number}`
}
