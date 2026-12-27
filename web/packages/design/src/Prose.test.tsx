import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { Prose } from './Prose'

const shown = (text: string, links = true) => render(<Prose text={text} links={links} />).container
const addresses = () => screen.queryAllByRole('link').map((link) => link.getAttribute('href'))

it('shows paragraphs, and web addresses as links', () => {
  const container = shown('Mehr auf https://www.stadt-zuerich.ch/hitze.\n \nDanke\n\n\n\n')
  expect(container.innerHTML).toBe(
    '<p class="ws-prose">Mehr auf <a href="https://www.stadt-zuerich.ch/hitze" target="_blank" ' +
      'rel="noreferrer">https://www.stadt-zuerich.ch/hitze</a>.</p><p class="ws-prose">Danke</p>',
  )
})

it('leaves out paragraphs without words', () => {
  expect(shown('a\n\nb\n \n\nc\n\n ').innerHTML).toBe(
    ['a', 'b', 'c'].map((words) => `<p class="ws-prose">${words}</p>`).join(''),
  )
})

it('shows bold words, and words that lead somewhere', () => {
  const container = shown(
    '**Wer**, **5**: die [Stadt Zürich](https://a.ch/b) und **die [Uni](https://c.ch)\nBern**, *5*',
  )
  expect(container).toHaveTextContent('Wer, 5: die Stadt Zürich und die Uni Bern, *5*')
  expect([...container.querySelectorAll('strong')].map((bold) => bold.textContent)).toEqual([
    'Wer',
    '5',
    'die Uni\nBern',
  ])
  expect(addresses()).toEqual(['https://a.ch/b', 'https://c.ch'])
})

it('shows a bold web address without its stars', () => {
  expect(shown('**https://a.ch**')).toHaveTextContent(/^https:\/\/a\.ch$/)
  expect(addresses()).toEqual(['https://a.ch'])
})

it('[U10] leaves everything else as it was written', () => {
  for (const text of [
    '<img src="https://a.example/x.png" onerror="alert(1)">',
    '<script>alert(1)</script>',
    '[hier](javascript:alert(1))',
    '[hier](http://a.example)',
    '[hier](https://a.example/"onclick="alert(1))',
    '** a ** b',
    '****',
  ]) {
    const container = shown(text)
    expect(container).toHaveTextContent(text)
    expect(container.querySelectorAll('p :not(a)')).toHaveLength(0)
    expect(addresses().every((address) => address?.startsWith('https://a.example/'))).toBe(true)
  }
})

it('[A17] leads nowhere on a shared tablet, and still says the addresses', () => {
  const container = shown('**Mehr** bei der [Stadt](https://a.ch) und https://b.ch', false)
  expect(container).toHaveTextContent('Mehr bei der Stadt (https://a.ch) und https://b.ch')
  expect(addresses()).toEqual([])
})
