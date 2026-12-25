import type { Credit } from './types'

/** Who the data comes from. Every view shows it, always. */
export function credits(list: readonly Credit[]): HTMLElement {
  const line = document.createElement('p')
  line.className = 'viewer-credits'
  list.forEach(({ text, url }, i) => {
    if (i > 0) line.append(' · ')
    if (!url) {
      line.append(text)
      return
    }
    const link = document.createElement('a')
    Object.assign(link, { href: url, textContent: text, target: '_blank', rel: 'noreferrer' })
    line.append(link)
  })
  return line
}
