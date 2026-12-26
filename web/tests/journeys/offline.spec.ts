import { expect, test } from '@playwright/test'

test('the browser cannot reach the internet', async ({ page }) => {
  await expect(page.goto('https://192.0.2.1/')).rejects.toThrow('ERR_NAME_NOT_RESOLVED')
})
