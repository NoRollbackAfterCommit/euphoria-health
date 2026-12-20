import { expect, main, settled, test } from './fixtures'

/** Every module: home path, hero title and the shell tabs (label -> path). Mirrors web/src/modules/*\/index.tsx. */
const MODULES = [
  { name: 'Suite home', home: '/', tabs: [['My tasks', '/tasks'], ['Users', '/admin/users'], ['Rules', '/admin/rules'], ['Audit', '/admin/audit'],
    ['Local AI', '/admin/ai'], ['Privacy', '/admin/consent'], ['Connections', '/admin/connections'], ['Library', '/admin/library'], ['Foundations', '/foundations']] },
  { name: 'Lab Reports', home: '/reports', tabs: [['On hold', '/reports/holds'], ['History', '/reports/history'], ['Tests', '/reports/tests'],
    ['Delivery', '/reports/delivery'], ['Activity', '/reports/activity'], ['Settings', '/reports/settings']] },
  { name: 'Claims', home: '/claims', tabs: [['Start', '/claims/new'], ['Approve', '/claims/approve'], ['Queries', '/claims/queries'],
    ['Outcomes', '/claims/outcomes'], ['Rules', '/claims/rules']] },
  { name: 'Aftercare', home: '/aftercare', tabs: [["Today's calls", '/aftercare/calls'], ['Enrol', '/aftercare/enrol'], ['Follow-ups', '/aftercare/follow-ups'],
    ['Scripts', '/aftercare/scripts'], ['Results', '/aftercare/results'], ['Settings', '/aftercare/settings']] },
  { name: 'Scribe', home: '/scribe', tabs: [['Signed notes', '/scribe/signed'], ['Templates', '/scribe/templates'], ['Formulary', '/scribe/formulary'],
    ['Quality', '/scribe/quality'], ['Settings', '/scribe/settings']] },
  { name: 'Infection Watch', home: '/infection', tabs: [['Line list', '/infection/line-list'], ['Antibiogram', '/infection/antibiogram'], ['Trends', '/infection/trends'],
    ['Antibiotic use', '/infection/use'], ['Devices', '/infection/devices'], ['Committee report', '/infection/report'],
    ['Connections', '/infection/connections'], ['Thresholds', '/infection/thresholds']] },
  { name: 'Physio', home: '/physio', tabs: [['Tasks', '/physio/tasks'], ['Exercise library', '/physio/exercises'], ['Clinic results', '/physio/results'],
    ['Clinic settings', '/physio/settings']] },
  { name: 'Elder Care', home: '/eldercare', tabs: [['Review past alerts', '/eldercare/alerts'], ['Install a home', '/eldercare/install']] },
] as const

const tabBar = (page: import('@playwright/test').Page) => page.locator('header + div')

for (const m of MODULES) {
  test.describe(`smoke: ${m.name}`, () => {
    test('home loads with hero', async ({ page }) => {
      await page.goto(m.home)
      await expect(page.locator('header').getByText(m.name, { exact: true })).toBeVisible()
      const hero = main(page).locator('[data-page-header]').filter({ has: page.locator('h1') }).first()
      await expect(hero).toBeVisible()
      await expect(hero.locator('h1')).not.toBeEmpty()
      await settled(page)
    })

    for (const [label, path] of m.tabs) {
      test(`tab: ${label}`, async ({ page }) => {
        await page.goto(m.home)
        await tabBar(page).getByRole('link', { name: label, exact: true }).click()
        // Some tabs open their first record (e.g. History -> /reports/history/<patient>), so match the tab path as a prefix.
        await expect(page).toHaveURL(new RegExp(`:\\d+${path.replace(/[/-]/g, '\\$&')}(/[^?]*)?(\\?.*)?$`))
        await expect(main(page).getByRole('heading').first()).toBeVisible()
        await settled(page)
      })
    }
  })
}
