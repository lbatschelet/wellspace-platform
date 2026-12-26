import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { Prose } from './Prose'

const TEXT = 'Mehr auf https://www.stadt-zuerich.ch/hitze.\n\nDanke, javascript:alert(1)'

it('shows paragraphs, and web addresses as links', () => {
  const { container } = render(<Prose text={TEXT} links />)
  expect(container.querySelectorAll('p')).toHaveLength(2)
  const links = screen.getAllByRole('link')
  expect(links.map((link) => link.getAttribute('href'))).toEqual(['https://www.stadt-zuerich.ch/hitze'])
  expect(container).toHaveTextContent('Mehr auf https://www.stadt-zuerich.ch/hitze.Danke')
})

it('[A17] leads nowhere on a shared tablet', () => {
  render(<Prose text={TEXT} links={false} />)
  expect(screen.queryByRole('link')).toBeNull()
})
