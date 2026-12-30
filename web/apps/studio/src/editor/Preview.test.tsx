import type { QuestionOf } from '@wellspace/api'
import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { fireEvent, screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { asking, openPart } from '../../../../tests/editor-world'

it('shows a photo question as participants see it', async () => {
  const view = QUESTION_TYPES.photo.create('view', { de: 'Aussicht' })
  await openPart('Questions', asking(view))
  expect(screen.getByLabelText('Take a photo')).toBeInTheDocument()
  expect(screen.getByText(/Please show no faces and write no names/)).toBeVisible()
})

it('shows what follows once somebody has pointed at a spot, without a map', async () => {
  const spots = QUESTION_TYPES.spots.create('hot', { de: 'Wo ist es heiss?' })
  await openPart('Questions', asking(spots))
  fireEvent.click(screen.getByRole('button', { name: 'Point at a spot on the map' }))
  expect(await screen.findByRole('textbox', { name: 'Spot 1: Why this spot?' })).toBeVisible()
})

it('shows every statement of a question block, as participants see them one by one', async () => {
  const option = (key: string) => ({ key, label: { de: key }, retired: false })
  const block = {
    ...(QUESTION_TYPES.block.create('sound', { de: 'Klang' }) as QuestionOf<'block'>),
    options: [option('nein'), option('ja')],
    statements: [option('ruhig'), option('laut')],
  }
  await openPart('Questions', asking(block))
  fireEvent.click(within(screen.getByRole('group', { name: 'ruhig' })).getByRole('radio', { name: 'ja' }))
  const [no, yes] = within(screen.getByRole('group', { name: 'laut' })).getAllByRole('radio')
  expect(no).not.toBeChecked()
  expect(yes).not.toBeChecked()
  expect(screen.getAllByRole('group', { name: 'Klang' })).toHaveLength(2)
})
