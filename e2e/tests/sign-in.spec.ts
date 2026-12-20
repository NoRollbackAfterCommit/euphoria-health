import { expect, test } from './fixtures'

test.describe('sign-in through the UI', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test('signed-out visitor is sent to sign-in', async ({ page }) => {
    await page.goto('/claims')
    await expect(page).toHaveURL(/\/sign-in$/)
    await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  })

  test('deployment claims follow the server: stub AI is not called local AI', async ({ page }) => {
    // The e2e API runs with the stub engines (EH_*_BACKEND unset), so the page must not claim "Local AI running".
    await page.setViewportSize({ width: 1280, height: 800 })
    await page.goto('/sign-in')
    await expect(page.getByText('AI: demonstration mode').first()).toBeVisible()
    await expect(page.getByText('Local AI running')).toHaveCount(0)
    await expect(page.getByText('No passwords')).toBeVisible()
  })

  for (const who of [{ phone: '9000000000', name: 'Demo Admin' }, { phone: '9000000005', name: 'Soma Dutta' }]) {
    test(`${who.name} signs in with code 123456`, async ({ page }) => {
      await page.goto('/sign-in')
      await page.getByLabel('Phone or email').fill(who.phone)
      await page.getByRole('button', { name: 'Send code' }).click()
      await expect(page.getByText(`Code sent to ${who.phone}`)).toBeVisible()
      const signIn = page.getByRole('button', { name: 'Sign in' })
      await expect(signIn).toBeDisabled()
      for (const [i, d] of [...'123456'].entries()) await page.getByLabel(`Digit ${i + 1}`).fill(d)
      await signIn.click()
      await expect(page).toHaveURL(/\/$/)
      await expect(page.locator('header').getByText(who.name)).toBeVisible()
      expect(await page.evaluate(() => localStorage.getItem('eh_token'))).toBeTruthy()

      await page.getByRole('button', { name: 'Sign out' }).click()
      await expect(page).toHaveURL(/\/sign-in$/)
    })
  }
})
