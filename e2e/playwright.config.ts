import { existsSync } from 'node:fs'
import { defineConfig, devices } from '@playwright/test'
import { API_PORT, API_URL, DATABASE_URL, WEB_PORT, WEB_URL } from './env'

// Local sandboxes ship a preinstalled Chromium; CI installs its own with `playwright install`.
const LOCAL_CHROMIUM = process.env.PW_CHROMIUM_PATH ?? '/opt/pw-browsers/chromium'
const executablePath = existsSync(LOCAL_CHROMIUM) ? LOCAL_CHROMIUM : undefined

export default defineConfig({
  testDir: './tests',
  globalSetup: './global-setup.ts',
  fullyParallel: true,
  workers: 2,
  retries: process.env.CI ? 1 : 0,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: WEB_URL,
    trace: 'off',
    screenshot: 'only-on-failure',
    viewport: { width: 1440, height: 900 },
    launchOptions: executablePath ? { executablePath } : {},
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } }],
  webServer: [
    {
      command: `.venv/bin/uvicorn app.main:app --port ${API_PORT}`,
      cwd: '../backend',
      url: `${API_URL}/api/auth/organisations`,
      env: { EH_DATABASE_URL: DATABASE_URL },
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort --bypass-lock`,
      cwd: '../web',
      url: WEB_URL,
      env: { VITE_API_TARGET: API_URL },
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
})
