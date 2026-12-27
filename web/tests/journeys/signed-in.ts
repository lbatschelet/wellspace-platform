import AxeBuilder from '@axe-core/playwright'
import type { Page } from '@playwright/test'

import { type Device, expect } from './device'

export async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.flatMap(({ id, nodes }) => nodes.map((node) => `${id}: ${node.html}`))).toEqual([])
}

export async function signIn(page: Page, device: Device | null) {
  await page.goto('/studio')
  if (device) await page.getByRole('button', { name: 'Sign in with a passkey' }).click()
  await expect(page.getByRole('heading', { name: 'Your projects' })).toBeVisible()
}
