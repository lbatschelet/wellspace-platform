import { expect, it } from 'vitest'

import { addressOf, bold, type Chosen, linkAt, withLink } from './marks'

/** A text in which ‹ and › stand around what is chosen, or | where the cursor is. */
function chosen(marked: string): Chosen {
  const text = marked.replace('|', '‹›')
  const start = text.indexOf('‹')
  return { text: text.replace(/[‹›]/g, ''), start, end: text.indexOf('›') - 1 }
}
const marked = ({ text, start, end }: Chosen) =>
  `${text.slice(0, start)}‹${text.slice(start, end)}›${text.slice(end)}`

it.each([
  ['chosen words', 'Wer ‹wir sind› und', 'Wer ‹**wir sind**› und'],
  ['the word with the cursor', 'Bei Zür|ich, 8005', 'Bei ‹**Zürich**›, 8005'],
  ['the word before the cursor', 'Bei Zürich|', 'Bei ‹**Zürich**›'],
  ['nothing where no word is', 'Bei | Zürich', 'Bei ‹› Zürich'],
  ['words without the spaces around them', 'a‹ b › c', 'a‹ **b** › c'],
  ['every paragraph for itself', '‹a b\nc\n \nd›', '‹**a b\nc**\n \n**d**›'],
  ['all of it if a part is already', '‹a **b** c›', '‹**a b c**›'],
  ['a link as a whole', '[die ‹Stadt](https://a.ch)› x', '‹**[die Stadt](https://a.ch)**› x'],
  ['more of a bold piece', '**a b‹ c** d› e', '‹**a b c d**› e'],
  ['only what is chosen, right after a bold piece', '**a**‹b›**c**', '**a**‹**b**›**c**'],
])('makes bold: %s', (_, before, after) => {
  expect(marked(bold(chosen(before)))).toBe(after)
})

it.each([
  ['chosen with its stars', 'x ‹**a b**› y', 'x ‹a b› y'],
  ['chosen without them', 'x **‹a b›** y', 'x ‹a b› y'],
  ['with the cursor in it', 'x **a b|b c** y', 'x ‹a bb c› y'],
  ['in several paragraphs', '‹**a**\n\n**b**›', '‹a\n\nb›'],
])('makes bold words normal again: %s', (_, before, after) => {
  expect(marked(bold(chosen(before)))).toBe(after)
})

it.each([
  ['chosen words', 'Die ‹Stadt Zürich› hilft', { words: 'Stadt Zürich', address: '' }, 'Stadt Zürich'],
  ['a word', 'Die Sta|dt', { words: 'Stadt', address: '' }, 'Stadt'],
  ['a word before a link', 'Sta|dt [a](https://a.ch)', { words: 'Stadt', address: '' }, 'Stadt'],
  ['nothing', 'Die |', { words: '', address: '' }, ''],
  [
    'a link',
    '[a](https://a.ch) [b](https://b.ch|)',
    { words: 'b', address: 'https://b.ch' },
    '[b](https://b.ch)',
  ],
  [
    'more than a link',
    '‹[a](https://a.ch) b›',
    { words: '[a](https://a.ch) b', address: '' },
    '[a](https://a.ch) b',
  ],
])('finds what a link is made of: %s', (_, before, link, at) => {
  const found = linkAt(chosen(before))
  expect(found.link).toEqual(link)
  expect(found.at.text.slice(found.at.start, found.at.end)).toBe(at)
})

it.each([
  [' https://www.a.ch/b?c=d#e ', 'https://www.a.ch/b?c=d#e'],
  ['www.a.ch', 'https://www.a.ch/'],
  ['https://a.ch/b_(c) d', 'https://a.ch/b_%28c%29%20d'],
  ['HTTPS://a.ch', 'https://a.ch/'],
  ['www.a.ch/?to=http://b.ch', 'https://www.a.ch/?to=http://b.ch'],
  ['http://a.ch', undefined],
  ['http://a.ch/https://b.ch', undefined],
  ['javascript:alert(1)//a.ch', undefined],
  ['mailto:a@b.ch', undefined],
  ['hier', undefined],
  ['a.ch:hier', undefined],
  ['', undefined],
])('takes only secure web addresses: %s', (typed, address) => {
  expect(addressOf(typed)).toBe(address)
})

it('writes a link, also without words or with some that would break it', () => {
  const at = chosen('Bei ‹x› hier')
  expect(marked(withLink(at, { words: 'Stadt', address: 'https://a.ch/' }))).toBe(
    'Bei ‹[Stadt](https://a.ch/)› hier',
  )
  expect(withLink(at, { words: ' ', address: 'https://a.ch/' }).text).toBe(
    'Bei [https://a.ch/](https://a.ch/) hier',
  )
  expect(withLink(at, { words: 'a [b]\n c', address: 'https://a.ch/' }).text).toBe(
    'Bei [a b c](https://a.ch/) hier',
  )
})
