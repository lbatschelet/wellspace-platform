import { defineConfig, devices } from '@playwright/test'

const executablePath = process.env.CHROMIUM_PATH

const DESKTOP = { viewport: { width: 1280, height: 800 } }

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
    launchOptions: {
      ...(executablePath && { executablePath }),
      // The browser knows no address but this computer's: tests never use the internet.
      args: [
        '--no-proxy-server',
        '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
        // A microphone that beeps, on computers that have none, and nobody there to allow it.
        '--use-fake-device-for-media-stream',
        '--use-fake-ui-for-media-stream',
      ],
    },
  },
  projects: [
    { name: 'phone', testMatch: /participant/, use: { ...devices['Pixel 7'], locale: 'de-CH' } },
    { name: 'first-passkey', testMatch: /first-passkey/ },
    { name: 'studio', testMatch: /studio/, dependencies: ['first-passkey'], use: DESKTOP },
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
