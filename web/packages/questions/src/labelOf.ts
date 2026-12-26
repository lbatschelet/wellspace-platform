import type { Option } from '@wellspace/api'

import type { Say } from './types'

/** Options that are no longer offered keep their name. */
export function labelOf(options: readonly Option[], key: string, say: Say): string {
  const option = options.find((entry) => entry.key === key)
  return option ? say(option.label) : key
}
