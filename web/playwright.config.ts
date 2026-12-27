import { defineConfig, devices } from '@playwright/test'

const executablePath = process.env.CHROMIUM_PATH

// Neither browser knows an address but this computer's: tests never use the internet.
const CHROMIUM = {
  launchOptions: {
    ...(executablePath && { executablePath }),
    args: [
      '--no-proxy-server',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
      // A microphone that beeps, on computers that have none, and nobody there to allow it.
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
    ],
  },
}
/** Safari's engine. Whatever is not on this computer is sent to a proxy that does not exist. */
const WEBKIT = { launchOptions: { proxy: { server: 'http://localhost:9', bypass: 'localhost' } } }

/** Written by first-passkey.spec.ts. */
const SIGNED_IN = './tests/journeys/test-results/session.json'

const DESKTOP = { viewport: { width: 1280, height: 800 }, ...CHROMIUM }

/** Whole journeys through the real application, in a real browser. */
export default defineConfig({
  testDir: './tests/journeys',
  outputDir: './test-results',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  use: {
    baseURL: 'http://localhost:4200',
    locale: 'de-CH',
    screenshot: 'only-on-failure',
    // Colours are checked while nothing is still fading in.
    contextOptions: { reducedMotion: 'reduce' },
  },
  projects: [
    { name: 'phone', testMatch: /participant/, use: { ...devices['Pixel 7'], ...CHROMIUM } },
    {
      name: 'iphone',
      testMatch: /participant|offline|shadows/,
      // Playwright's build of the engine has no recorder. iPhones have one.
      grepInvert: /a recording can be heard/,
      use: { ...devices['iPhone 15'], ...WEBKIT },
    },
    { name: 'first-passkey', testMatch: /first-passkey/, use: CHROMIUM },
    { name: 'studio', testMatch: /studio/, dependencies: ['first-passkey'], use: DESKTOP },
    {
      name: 'studio-safari',
      testMatch: /studio/,
      // The one journey that uses nearly all of the studio.
      grep: /an owner makes a place and a survey/,
      dependencies: ['first-passkey'],
      use: { ...devices['Desktop Safari'], ...WEBKIT, storageState: SIGNED_IN },
    },
    {
      name: 'desktop',
      testMatch: /participant|offline|shadows/,
      use: DESKTOP,
    },
  ],
  webServer: {
    command: './scripts/test-server.sh',
    url: 'http://localhost:4200/health',
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
