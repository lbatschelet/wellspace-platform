import { defineConfig, devices } from '@playwright/test'

const executablePath = process.env.CHROMIUM_PATH

/** Opens the gallery on a phone and a desktop, checks accessibility and leaves screenshots in dist/screens/. */
export default defineConfig({
  testDir: './src',
  outputDir: './dist/screens',
  testMatch: '*.spec.ts',
  fullyParallel: true,
  use: {
    baseURL: 'http://localhost:4180',
    launchOptions: executablePath ? { executablePath } : {},
  },
  projects: [
    { name: 'phone', use: { ...devices['Pixel 7'] } },
    { name: 'desktop', use: { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 } },
  ],
  webServer: { command: 'vite build && vite preview --port 4180 --strictPort', port: 4180 },
})
