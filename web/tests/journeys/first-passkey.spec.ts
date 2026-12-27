import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { expect, test } from '@playwright/test'

import { keep, KEPT, newDevice } from './device'

test('the link of the example survey leads to a first passkey', async ({ page }) => {
  const device = await newDevice(page)
  await page.goto(readFileSync(join(KEPT, 'link'), 'utf8').trim())
  await page.getByRole('button', { name: 'Passkey erstellen' }).click()
  await expect(page.getByRole('heading', { name: 'Deine Projekte' })).toBeVisible()
  const [passkey] = await device.passkeys()
  keep(passkey)
  await page.context().storageState({ path: join(KEPT, 'session.json') })
})
