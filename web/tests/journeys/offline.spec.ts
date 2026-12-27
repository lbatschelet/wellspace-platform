import { expect, test } from '@playwright/test'

test('the browser cannot reach the internet', async ({ page, browserName }) => {
  const refused = browserName === 'webkit' ? 'Could not connect to proxy' : 'ERR_NAME_NOT_RESOLVED'
  await expect(page.goto('https://192.0.2.1/')).rejects.toThrow(refused)
})
