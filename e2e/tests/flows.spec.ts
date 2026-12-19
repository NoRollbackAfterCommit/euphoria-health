import { apiGet, expect, main, settled, test } from './fixtures'

/* Real flows as the demo admin (every staff role). Each test works on a different seeded record, so they can run in parallel. */

test('My tasks: approve a task', async ({ page }) => {
  const { items } = await apiGet<{ items: { id: string; title: string; subject_table: string | null; status: string }[] }>('/platform/tasks?filter=all')
  const task = items.find((t) => t.subject_table === 'core.extraction' && t.status === 'open') ?? items[0]
  await page.goto(`/tasks?id=${task.id}`)
  await expect(main(page).getByRole('heading', { name: task.title, level: 2 })).toBeVisible()
  await page.getByRole('button', { name: 'Approve and send', exact: true }).click()
  await expect(page).not.toHaveURL(new RegExp(task.id))
  await expect.poll(async () => (await apiGet<{ status: string }>(`/platform/tasks/${task.id}`)).status).not.toBe('open')
  await page.goto(`/tasks?id=${task.id}`)
  await expect(main(page).getByText('This task is closed')).toBeVisible()
})

test('Lab Reports: release a held critical result', async ({ page }) => {
  const held = await apiGet<{ id: string; test: string; patient: { name: string } }[]>('/reports/holds/list?state=held')
  const h = held[0]
  await page.goto(`/reports/holds?id=${h.id}`)
  await expect(main(page).getByText(new RegExp(`${h.test} is (above|below) the critical limit`))).toBeVisible()
  await page.getByRole('button', { name: 'Release result' }).click()
  await expect.poll(async () => (await apiGet<{ id: string }[]>('/reports/holds/list?state=held')).map((x) => x.id)).not.toContain(h.id)
  await main(page).getByRole('button', { name: /Released today/ }).click()
  await expect(main(page).getByRole('button').filter({ hasText: h.patient.name }).filter({ hasText: h.test })).toBeVisible()
  await settled(page)
})

test('Claims: open a claim file and run the readiness check', async ({ page }) => {
  const queue = await apiGet<{ id: string; readiness: string; patient: { name: string } }[]>('/claims/queue')
  const c = queue.find((x) => x.readiness === 'not_ready') ?? queue[0]
  await page.goto('/claims')
  await main(page).locator('div.cursor-pointer').filter({ hasText: c.patient.name }).first().click()
  await expect(page).toHaveURL(new RegExp(`/claims/${c.id}(/check)?$`))
  if (!page.url().endsWith('/check')) {
    await expect(main(page).getByText('Checklist')).toBeVisible()
    await main(page).getByRole('button', { name: 'Run readiness check' }).click()
  }
  await expect(page).toHaveURL(new RegExp(`/claims/${c.id}/check$`))
  await expect(main(page).getByRole('button', { name: 'Check again' })).toBeVisible()
  await expect(main(page).getByText(/^Checked /)).toBeVisible()
  await settled(page)
})

test('Scribe: sign a draft note', async ({ page }) => {
  const today = await apiGet<{ items: { state: string; note_id: string; patient: { name: string } }[] }>('/scribe/today')
  const n = today.items.find((i) => i.state === 'draft_ready')!
  await page.goto('/scribe')
  await main(page).getByText(n.patient.name).first().click()
  await expect(page).toHaveURL(new RegExp(`/scribe/note/${n.note_id}/sign$`))
  await expect(main(page).getByRole('heading', { name: new RegExp(`^Sign and send · ${n.patient.name}`) })).toBeVisible()
  await page.getByRole('button', { name: 'Sign as Demo Admin' }).click()
  await expect(main(page).getByText('Approved by Demo Admin')).toBeVisible()
  await expect(main(page).getByRole('button', { name: 'Next patient' })).toBeVisible()
  await page.reload()
  await expect(main(page).getByRole('heading', { name: new RegExp(`^Signed note · ${n.patient.name}`) })).toBeVisible()
})

test('Infection Watch: dismiss a cluster with a reason', async ({ page }) => {
  await page.goto('/infection')
  await main(page).getByRole('button', { name: 'Review cluster' }).click()
  await expect(page).toHaveURL(/\/infection\/cluster\/[0-9a-f-]+$/)
  await expect(main(page).getByRole('heading', { name: /^Possible cluster in / })).toBeVisible()
  await page.getByRole('button', { name: 'Dismiss with a reason' }).click()
  const modal = page.locator('.fixed.inset-0').filter({ has: page.getByRole('heading', { name: 'Dismiss this flag' }) })
  const submit = modal.getByRole('button', { name: 'Dismiss this flag' })
  await expect(submit).toBeDisabled()
  await modal.locator('button.w-full').first().click()
  await expect(submit).toBeEnabled()
  await submit.click()
  await expect(main(page).getByText('Dismissed by Demo Admin')).toBeVisible()
})

test('Elder Care: close an open alert as a false alarm', async ({ page }) => {
  const { items } = await apiGet<{ items: { resident: string; open_alert: { id: string } | null; state: string }[] }>('/eldercare/homes')
  const home = items.find((h) => h.state === 'alert' && h.open_alert)!
  await page.goto('/eldercare')
  await main(page).getByText(home.resident).first().click()
  await expect(page).toHaveURL(new RegExp(`/eldercare/alerts/${home.open_alert!.id}$`))
  await expect(main(page).getByText('Alert in progress')).toBeVisible()
  await main(page).getByRole('button', { name: 'False alarm' }).click()
  await expect(page.getByRole('heading', { name: 'Close: False alarm' })).toBeVisible()
  await page.getByRole('button', { name: 'Close alert' }).click()
  await expect(main(page).getByText('Alert closed')).toBeVisible()
  await expect(main(page).getByText('Closed by Demo Admin')).toBeVisible()
})
