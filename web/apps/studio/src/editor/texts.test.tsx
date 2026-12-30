import { QUESTION_TYPES } from '@wellspace/questions/editors'
import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { asking, openPart } from '../../../../tests/editor-world'

const FULL = asking(QUESTION_TYPES.slider.create('mood', { de: 'Stimmung' }))

it('writes the texts in every language of the survey', async () => {
  const { user, saved } = await openPart('Texts', FULL)
  expect(screen.getByRole('switch', { name: 'German' })).toBeDisabled()
  await user.click(screen.getByRole('switch', { name: 'French' }))
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  await user.type(screen.getByLabelText('Title (fr)'), 'Chaleur')
  await user.type(screen.getByLabelText('Information (fr)'), 'Info')
  await user.type(screen.getByLabelText('Consent, optional (fr)'), 'Oui')
  await user.selectOptions(screen.getByLabelText('Default language'), 'fr')
  expect(await saved()).toMatchObject({
    ...{ languages: ['de', 'fr'], default_language: 'fr', title: { de: 'Hitze', fr: 'Chaleur' } },
    ...{ info: { fr: 'Info' }, consent: { fr: 'Oui' } },
  })
})

it('[V5] writes on in the default language once the other one is taken out', async () => {
  const { user, saved } = await openPart('Texts', { ...FULL, languages: ['de', 'fr'] })
  await user.selectOptions(screen.getByLabelText('Language you are writing in'), 'fr')
  await user.click(screen.getByRole('switch', { name: 'French' }))
  expect(screen.getByLabelText('Title (de)')).toHaveValue('Hitze')
  expect(screen.queryByLabelText('Title (fr)')).toBeNull()
  const languages = within(screen.getByLabelText('Language you are writing in')).getAllByRole('option')
  expect(languages.map(({ textContent }) => textContent)).toEqual(['German'])
  expect((await saved()).languages).toEqual(['de'])
})
