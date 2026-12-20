import { apiGet, expect, main, settled, test } from './fixtures'

/* Clinical library (docs/LIBRARY.md). Relies only on seeded sources and the Euphoria content packs. */

type Hit = { id: string; display: string; kind: string }
const hits = (d: unknown): Hit[] => (Array.isArray(d) ? d : ((d as { items?: Hit[] }).items ?? []))

test('Library: overview shows source cards and KPIs', async ({ page }) => {
  await page.goto('/')
  await page.locator('header + div').getByRole('link', { name: 'Library', exact: true }).click()
  await expect(page).toHaveURL(/\/admin\/library$/)
  await expect(main(page).getByRole('heading', { name: 'Clinical library' })).toBeVisible()
  await expect(main(page).getByTestId('source-card').first()).toBeVisible()
  await expect(main(page).getByText('Items in the library')).toBeVisible()
  await expect(main(page).getByText('Updates for your catalogue').first()).toBeVisible()
  await settled(page)
})

test('Library: search finds haemoglobin and opens its detail', async ({ page }) => {
  await page.goto('/admin/library/browse')
  const box = main(page).getByRole('textbox', { name: 'Search the library' })
  await box.fill('haemoglobin')
  const card = main(page).getByTestId('library-result').filter({ hasText: /h(a)?emoglobin|\bHb\b/i }).first()
  await expect(card).toBeVisible()
  await card.click()
  const drawer = page.getByRole('dialog')
  await expect(drawer).toBeVisible()
  await expect(drawer.getByText(/h(a)?emoglobin/i).first()).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(drawer).toHaveCount(0)
  await settled(page)
})

test('Library: kind filter narrows to lab tests', async ({ page }) => {
  await page.goto('/admin/library/browse')
  await main(page).getByRole('group', { name: 'Kind' }).getByRole('button', { name: 'Lab tests' }).click()
  await expect(page).toHaveURL(/kind=lab_test/)
  await main(page).getByRole('textbox', { name: 'Search the library' }).fill('Hb')
  await expect(main(page).getByTestId('library-result').first()).toBeVisible()
  await settled(page)
})

test('Library: releases and catalogue updates load', async ({ page }) => {
  await page.goto('/admin/library/releases')
  await expect(main(page).getByRole('heading', { name: 'Releases', level: 1 })).toBeVisible()
  await settled(page)
  const first = main(page).getByTestId('release-list').locator('div.cursor-pointer').first()
  if (await first.count()) {
    await first.click()
    await expect(page).toHaveURL(/\/admin\/library\/releases\/[0-9a-f-]+/)
    await expect(main(page).getByTestId('release-detail')).toBeVisible()
    await settled(page)
  }
  await main(page).getByRole('link', { name: /Catalogue updates/ }).click()
  await expect(main(page).getByRole('heading', { name: 'Catalogue updates', level: 1 })).toBeVisible()
  await settled(page)
})

test('Dictionary: Ctrl+K opens the quick search from any page', async ({ page }) => {
  let term: Hit | undefined
  for (const q of ['fever', 'anaemia', 'diabetes', 'hypertension', 'blood']) {
    term = hits(await apiGet(`/library/search?q=${q}&kind=term&limit=1`))[0]
    if (term) break
  }
  await page.goto('/tasks')
  await settled(page)
  await page.keyboard.press('Control+k')
  const dialog = page.getByRole('dialog', { name: 'Medical dictionary' })
  await expect(dialog).toBeVisible()
  await dialog.getByRole('textbox', { name: 'Dictionary search' }).fill(term ? term.display : 'zzqx')
  if (term) await expect(dialog.getByTestId('dictionary-detail')).toContainText(term.display)
  else await expect(dialog.getByText('No term found')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})
