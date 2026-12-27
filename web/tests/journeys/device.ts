import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

import { test as base, type CDPSession, type Page } from '@playwright/test'

export { expect } from '@playwright/test'

/** A made-up device that keeps passkeys, inside the browser. */
export interface Device {
  /** Whether its owner confirms, or somebody else is holding it. */
  confirm: (yes: boolean) => Promise<void>
  passkeys: () => Promise<Passkey[]>
  add: (passkey: Passkey) => Promise<void>
}

type Passkey = Awaited<ReturnType<typeof credentials>>[number]

const credentials = async (session: CDPSession, authenticatorId: string) =>
  (await session.send('WebAuthn.getCredentials', { authenticatorId })).credentials

/** Connects one to this page. */
export async function newDevice(page: Page): Promise<Device> {
  const session = await page.context().newCDPSession(page)
  await session.send('WebAuthn.enable')
  const { authenticatorId } = await session.send('WebAuthn.addVirtualAuthenticator', {
    options: {
      ...{ protocol: 'ctap2', transport: 'internal', automaticPresenceSimulation: true },
      ...{ hasResidentKey: true, hasUserVerification: true, isUserVerified: true },
    },
  })
  return {
    confirm: async (isUserVerified) => {
      await session.send('WebAuthn.setUserVerified', { authenticatorId, isUserVerified })
    },
    passkeys: () => credentials(session, authenticatorId),
    add: async (credential) => {
      await session.send('WebAuthn.addCredential', { authenticatorId, credential })
    },
  }
}

/** Not where Playwright keeps its results, because it empties that folder. */
export const KEPT = join(import.meta.dirname, 'test-results')

export function keep(passkey: Passkey | undefined) {
  writeFileSync(join(KEPT, 'passkey.json'), JSON.stringify(passkey))
}

/**
 * Tests whose page has the device of the person who made the example survey. Safari's engine offers no made-up
 * device. There, that person is already signed in instead, see playwright.config.ts.
 */
export const test = base.extend<{ device: Device | null }>({
  device: [
    async ({ page, browserName }, use) => {
      if (browserName !== 'chromium') {
        await use(null)
        return
      }
      const device = await newDevice(page)
      await device.add(JSON.parse(readFileSync(join(KEPT, 'passkey.json'), 'utf8')) as Passkey)
      await use(device)
    },
    { auto: true },
  ],
})
