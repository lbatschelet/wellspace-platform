import { expect, it } from 'vitest'

import { credits } from './credits'

it('[D7] names every source, with a link where there is one', () => {
  const line = credits([{ text: '© swisstopo', url: 'https://example.com' }, { text: 'Ada' }])
  expect(line).toHaveTextContent('© swisstopo · Ada')
  expect(line.querySelectorAll('a')).toHaveLength(1)
})
