import { expect, test } from './device'
import { accessible, signIn } from './signed-in'

test.use({ locale: 'en-GB' })

test('a participant reports a problem, and an administrator makes an issue of it', async ({
  page,
  browser,
  device,
}) => {
  const small = await browser.newContext({ locale: 'en-GB', viewport: { width: 360, height: 740 } })
  const phone = await small.newPage()
  await phone.goto('/s/turbinenplatz')
  await phone.getByRole('button', { name: 'Report a problem or an idea' }).click()
  await phone.getByLabel('What would you like to tell us?').fill('Lea here, nothing moves')
  await expect(phone.getByText('/s/turbinenplatz')).toBeVisible()
  await accessible(phone)
  await phone.getByRole('button', { name: 'Send' }).click()
  await expect(phone.getByText('Thank you! Your report has arrived.')).toBeVisible()

  await signIn(page, device)
  await page.getByRole('link', { name: /^See \d+ new reports$/ }).click()
  await expect(page.getByText('Lea here, nothing moves')).toBeVisible()
  await accessible(page)
  await page.getByRole('button', { name: 'Make an issue of it' }).first().click()
  await page.getByLabel('Problem in one sentence').fill('The place stands still')
  await page.getByLabel('What happens, and what should happen instead?').fill('It should turn.')
  await accessible(page)
  await page.getByRole('button', { name: 'Close' }).click()
  await page.getByRole('link', { name: 'Report a problem or an idea' }).click()
  await expect(page.getByRole('button', { name: 'Send' })).toBeVisible()
  await accessible(page)
})
