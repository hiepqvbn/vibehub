import { defineConfig } from '@playwright/test'

const baseURL = process.env.VIBEHUB_TEST_URL
if (!baseURL) throw new Error('Run make test-browser from the project root to start the isolated test catalog.')

export default defineConfig({
  testDir: './tests',
  workers: 1,
  timeout: 35_000,
  reporter: 'list',
  use: {
    baseURL,
    browserName: 'chromium',
    viewport: { width: 1440, height: 1000 },
    launchOptions: { executablePath: process.env.VIBEHUB_BROWSER_EXECUTABLE },
    screenshot: 'only-on-failure',
  },
})
