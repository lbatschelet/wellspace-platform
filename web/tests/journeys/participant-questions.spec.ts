import { expect, test } from '@playwright/test'

import { accessible, answer, goTo, markSpot, open, send } from './survey'

test('statements of a question block come one by one and keep their answers', async ({ page }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await goTo(page, 'Wie klingt es hier?')
  const statement = page.getByRole('group', { name: /^Die Geräusche sind/ })
  const given: Record<string, string> = {}
  for (const step of ['wenig', 'sehr', 'Weiss nicht']) {
    await expect(statement).toHaveCount(1)
    await accessible(page)
    await expect(page.getByRole('radio', { checked: true })).toHaveCount(0)
    await page.getByRole('radio', { name: step, exact: true }).check()
    given[(await statement.locator('legend').textContent()) ?? ''] = step
    await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  }
  expect(Object.keys(given)).toHaveLength(3)
  await page.getByRole('button', { name: 'Zurück' }).click()
  await expect(page.getByRole('radio', { name: 'Weiss nicht' })).toBeChecked()
  await send(page)
  await page.getByRole('button', { name: 'Fertig' }).click()
  await page.getByRole('button', { name: 'Deine Stelle' }).click()
  for (const [name, step] of Object.entries(given)) {
    await expect(page.getByText(`${name}: ${step}`)).toBeVisible()
  }
})

test('a ranking is made by tapping, and every place has to be given away', async ({ page }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await goTo(page, 'Was hilft hier am meisten gegen Hitze?')
  await accessible(page)
  const place = (name: string) => page.getByRole('button', { name })
  await place('Wasser').click()
  await place('Bäume').click()
  await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  await expect(page.getByText('Bitte vergib alle Plätze.')).toBeVisible()
  await place('Wasser').click()
  await place('Sonnensegel').click()
  await place('Wasser').click()
  await expect(place('Bäume')).toHaveAccessibleName('Bäume Platz 1')
  await expect(place('Bänke im Schatten')).toBeDisabled()
  await accessible(page)
  await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  await send(page)
  await page.getByRole('button', { name: 'Fertig' }).click()
  await page.getByRole('button', { name: 'Deine Stelle' }).click()
  await expect(page.getByText('1. Bäume, 2. Sonnensegel, 3. Wasser')).toBeVisible()
})
