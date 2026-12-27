import { File } from 'node:buffer'

import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { sendForms } from '../../../../tests/server'
import { openStudio, SURVEY } from '../../../../tests/studio-world'
import { newSurvey, withQuestion } from './document'

const FILE = new File(['square'], 'square.png', { type: 'image/png' })
const NUMBERS = ['0a1b2c3d-1', '4e5f6a7b-2']
const picture = (id: string | undefined) => ({ id, state: 'ready', url: `/pictures/${id}` })

it('[W4] adds pictures to a question, describes them, and shows them as participants see them', async () => {
  await sendForms()
  const question = QUESTION_TYPES.pictures.create('view', { de: 'Wo?' })
  let current = { ...SURVEY, document: withQuestion(newSurvey('Hitze'), question) }
  let sent = 0
  const { user } = openStudio('/projects/p1/surveys/s1/edit', {
    'GET /surveys/s1': () => current,
    'PUT /draft': ({ body }) =>
      (current = { ...current, ...(body as object), revision: current.revision + 1 }),
    'POST /pictures': () => picture(NUMBERS[sent++]),
    'GET /pictures/.*': ({ path }) => picture(path.split('/').at(-1)),
  })
  await user.click(await screen.findByRole('radio', { name: 'Questions' }))
  await user.click(screen.getByRole('button', { name: 'Wo?' }))
  const dialog = within(screen.getByRole('dialog'))
  for (const [index, name] of ['Allee', 'Platz'].entries()) {
    await user.upload(dialog.getByLabelText('Add a picture'), FILE as never)
    const own = await dialog.findByRole('img', { name: `Picture ${index + 1}` })
    expect(own).toHaveAttribute('src', `/pictures/${NUMBERS[index]}`)
    await user.type(dialog.getByRole('textbox', { name: `What picture ${index + 1} shows (de)` }), name)
  }
  await user.click(dialog.getByRole('radio', { name: 'Platz' }))
  expect(dialog.getByRole('img', { name: 'Platz' })).toHaveAttribute('src', `/pictures/${NUMBERS[1]}`)
  await user.click(screen.getByRole('button', { name: 'Done' }))
  await user.click(screen.getByRole('button', { name: 'Save' }))
  await screen.findByText('Everything is saved.')
  expect(current.document.questions).toMatchObject([
    {
      options: [
        { key: 'picture-0a1b2c3d', label: { de: 'Allee' }, picture: NUMBERS[0] },
        { key: 'picture-4e5f6a7b', label: { de: 'Platz' }, picture: NUMBERS[1] },
      ],
    },
  ])
})
