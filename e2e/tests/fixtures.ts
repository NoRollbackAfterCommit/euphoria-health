import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { test as base, expect, type Page } from '@playwright/test'
import { API_URL, authFile, type Persona } from '../env'

/** Token saved by global-setup for a persona. */
export function tokenFor(p: Persona): string {
  const state = JSON.parse(readFileSync(resolve(__dirname, '..', authFile(p)), 'utf8'))
  return state.origins[0].localStorage.find((x: { name: string }) => x.name === 'eh_token').value
}

/** Call the API directly as a persona (used to look up ids for flows). */
export async function apiGet<T = any>(path: string, p: Persona = 'admin'): Promise<T> {
  const res = await fetch(`${API_URL}/api${path}`, { headers: { Authorization: `Bearer ${tokenFor(p)}` } })
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`)
  return res.json() as Promise<T>
}

type Fixtures = { consoleErrors: string[] }

/**
 * Every test collects console errors, page errors and failed API calls; the test fails if any appear.
 * Tests that expect an error can clear `consoleErrors` before the end.
 */
export const test = base.extend<Fixtures>({
  storageState: async ({}, use) => use(resolve(__dirname, '..', authFile('admin'))),
  consoleErrors: [async ({ page }, use) => {
    const errors: string[] = []
    page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
    page.on('response', (r) => { if (r.url().includes('/api/') && r.status() >= 400) errors.push(`api ${r.status()}: ${r.request().method()} ${r.url()}`) })
    await use(errors)
    expect(errors, 'console / page / API errors').toEqual([])
  }, { auto: true }],
})

export { expect }

/** Main content area of the app shell. */
export const main = (page: Page) => page.locator('main')

/** Wait until loading spinners in the main area are gone and no "This did not load" state is shown. */
export async function settled(page: Page) {
  await expect(main(page).getByText(/^(Loading|Signing you in)/)).toHaveCount(0)
  await expect(main(page).getByText('This did not load')).toHaveCount(0)
}
