import { expect, main, settled, test } from './fixtures'

/* Physio: record an exercise with the computer's camera (web/src/modules/physio/pages/Record.tsx). */

test('Physio: the record page opens from the exercise library', async ({ page }) => {
  await page.goto('/physio/exercises')
  await main(page).getByRole('button', { name: 'Record an exercise' }).click()
  await expect(page).toHaveURL(/\/physio\/exercises\/record$/)
  await expect(main(page).getByRole('heading', { name: 'Record an exercise', level: 1 })).toBeVisible()
  await expect(main(page).getByRole('button', { name: 'Turn on the camera' })).toBeVisible()
  await expect(main(page).getByRole('button', { name: /^Record \(/ })).toBeDisabled()
  await settled(page)
})

test('Physio: a recording (simulated person, dev server only) is reviewed and saved as a draft', async ({ page }) => {
  test.setTimeout(45_000)
  await page.goto('/physio/exercises/record?simulate')
  await main(page).getByRole('button', { name: 'Turn on the camera' }).click()
  await main(page).getByRole('button', { name: /^Record \(/ }).click()
  const stop = main(page).getByRole('button', { name: 'Stop' })
  await expect(stop).toBeEnabled({ timeout: 15_000 })
  await page.waitForTimeout(2_500) // two knee bends of 2.4 s in all
  await stop.click()
  await expect(main(page).getByRole('button', { name: 'Save draft' })).toBeDisabled()
  await expect(main(page).getByRole('combobox', { name: /Joint measured/ })).toHaveValue('knee')
  await main(page).getByRole('textbox', { name: 'Name in English' }).fill('E2E recorded knee bend')
  await main(page).getByRole('button', { name: 'Save draft' }).click()
  await expect(page).toHaveURL(/\/physio\/exercises\/[0-9a-f-]{36}$/)
  await expect(main(page).getByRole('heading', { name: 'E2E recorded knee bend' })).toBeVisible()
  await expect(main(page).getByText('Recorded draft')).toBeVisible()
  await settled(page)
})
