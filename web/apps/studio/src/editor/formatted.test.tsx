import type { SurveyDocument } from '@wellspace/api'
import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { AS_REVIEWER, openStudio, SURVEY } from '../../../../tests/studio-world'
import { newSurvey } from './document'

const info = () => screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Information (de)' })
const tool = (name: string, of = 'Information') =>
  within(screen.getByRole('group', { name: `Format “${of}”` })).getByRole('button', { name })
const shown = (of = 'Information') => screen.getByRole('region', { name: `“${of}” as people see it` })
const bold = (words: string) => within(shown()).getByText(words, { selector: 'strong' })

async function texts(text: string, replies = {}) {
  const document: SurveyDocument = {
    ...newSurvey('Hitze'),
    languages: ['de', 'fr'],
    info: { de: text },
    consent: { de: 'Siehe [Regeln](https://a.ch/)' },
  }
  const studio = openStudio('/projects/p1/surveys/s1/edit', {
    ...replies,
    'GET /surveys/s1': () => ({ ...SURVEY, document }),
  })
  await studio.user.click(await screen.findByRole('radio', { name: 'Texts' }))
  return studio
}

it('makes chosen words bold, shows it, and keeps them chosen', async () => {
  const { user } = await texts('Wer wir sind')
  info().setSelectionRange(4, 12)
  await user.click(tool('Bold'))
  expect(info()).toHaveValue('Wer **wir sind**')
  expect(info()).toHaveFocus()
  expect([info().selectionStart, info().selectionEnd]).toEqual([4, 16])
  expect(bold('wir sind')).toBeVisible()
  await user.click(tool('Bold'))
  expect(info()).toHaveValue('Wer wir sind')
})

it('formats the translation, and leaves the text beside it as it is', async () => {
  const { user } = await texts('Wer wir sind')
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  const french = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Information (fr)' })
  await user.type(french, 'Nous')
  french.setSelectionRange(0, 4)
  await user.click(tool('Bold'))
  expect(french).toHaveValue('**Nous**')
  expect(info()).toHaveValue('Wer wir sind')
  expect(shown()).toHaveTextContent('Nous')
})

it('writes a link, and changes it later', async () => {
  const { user } = await texts('Die Stadt hilft')
  info().setSelectionRange(4, 9)
  await user.click(tool('Link'))
  const dialog = within(screen.getByRole('dialog', { name: 'Link' }))
  expect(dialog.getByLabelText('Words to press')).toHaveValue('Stadt')
  await user.type(dialog.getByLabelText('Words to press'), ' Bern')
  await user.type(dialog.getByLabelText('Web address'), 'www.bern.ch')
  await user.click(dialog.getByRole('button', { name: 'Done' }))
  expect(info()).toHaveValue('Die [Stadt Bern](https://www.bern.ch/) hilft')
  expect(screen.getByRole('link', { name: 'Stadt Bern' })).toHaveAttribute('href', 'https://www.bern.ch/')
  await user.click(tool('Link'))
  expect(screen.getByLabelText('Web address')).toHaveValue('https://www.bern.ch/')
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(info()).toHaveValue('Die [Stadt Bern](https://www.bern.ch/) hilft')
})

it('[V3] says which web addresses work', async () => {
  const { user } = await texts('Stadt')
  await user.click(tool('Link'))
  expect(screen.queryByRole('alert')).toBeNull()
  await user.type(screen.getByLabelText('Web address'), 'http://a.ch')
  expect(screen.queryByRole('alert')).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Done' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Only secure web addresses work')
  await user.type(screen.getByLabelText('Web address'), '/b')
  expect(screen.queryByRole('alert')).toBeNull()
  expect(info()).toHaveValue('Stadt')
})

it('formats every language for itself, and shows consent without anything to press', async () => {
  const { user } = await texts('Hallo')
  expect(shown('Consent, optional')).toHaveTextContent('Siehe Regeln (https://a.ch/)')
  expect(screen.queryByRole('link', { name: 'Regeln' })).toBeNull()
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  expect(screen.queryByRole('region', { name: /Information/ })).toBeNull()
  await user.type(screen.getByLabelText('Information (fr)'), 'Salut')
  await user.click(tool('Bold'))
  expect(screen.getByLabelText('Information (fr)')).toHaveValue('**Salut**')
  expect(bold('Salut').closest('[lang]')).toHaveAttribute('lang', 'fr')
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'de')
  expect(info()).toHaveValue('Hallo')
})

it('[V2] lets reviewers see the text as people do, and not change it', async () => {
  await texts('Die **Stadt**', AS_REVIEWER)
  expect(bold('Stadt')).toBeVisible()
  expect(tool('Bold')).toBeDisabled()
  expect(tool('Link')).toBeDisabled()
})
