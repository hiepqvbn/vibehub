import { expect, test, type Locator } from '@playwright/test'

test.use({ actionTimeout: 10_000 })

test('the operator installs, opens and keeps two independent Inventory instances', async ({ page, context }) => {
  test.skip(!process.env.VIBEHUB_TEST_IMAGE, 'Set VIBEHUB_TEST_IMAGE to exercise the real local package.')
  test.setTimeout(120_000)
  await page.goto('/my-apps')
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
  await page.getByLabel('Username').fill('browser-admin')
  await page.getByLabel('Password', { exact: true }).fill(process.env.VIBEHUB_TEST_PASSWORD ?? '')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/my-apps$/)

  const packages = page.getByRole('region', { name: 'Install on this Mac' })
  async function install(name: string) {
    await packages.getByRole('button', { name: 'Install Inventory', exact: true }).click()
    await packages.getByLabel('Instance name (optional)').fill(name)
    await packages.getByRole('button', { name: 'Install', exact: true }).click()
    const card = page.getByRole('article').filter({ has: page.getByRole('heading', { name, exact: true }) })
    await expect(card.getByText('Running', { exact: true })).toBeVisible({ timeout: 35_000 })
    return card
  }

  async function open(card: Locator, name: string) {
    const [tab] = await Promise.all([
      context.waitForEvent('page'), card.getByRole('button', { name: 'Open ' + name, exact: true }).click(),
    ])
    await expect(tab.getByRole('button', { name: 'Add item', exact: true })).toBeVisible()
    expect(new URL(tab.url()).hostname).toBe('localhost')
    expect(await tab.evaluate(() => window.opener)).toBeNull()
    return tab
  }

  const first = 'Browser Inventory A'
  const second = 'Browser Inventory B'
  const item = 'Fictional blue reading lamp'
  await page.setViewportSize({ width: 390, height: 850 })
  const a = await install(first)
  let app = await open(a, first)
  const aOrigin = new URL(app.url()).origin
  await app.getByRole('button', { name: 'Add item', exact: true }).click()
  await app.getByLabel('Item name', { exact: true }).fill(item)
  await app.getByLabel('Category', { exact: true }).selectOption('Home & kitchen')
  await app.getByRole('radio', { name: 'Life', exact: true }).check()
  await app.getByRole('button', { name: 'Save item' }).click()
  await expect(app.getByText(item, { exact: true })).toBeVisible()
  await app.close()

  await a.getByRole('button', { name: 'Stop', exact: true }).click()
  await expect(a.getByText('Stopped', { exact: true })).toBeVisible({ timeout: 18_000 })
  await expect(a.getByRole('button', { name: 'Open ' + first })).toBeDisabled()
  await a.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(a.getByText('Running', { exact: true })).toBeVisible({ timeout: 35_000 })
  const restarted = page.waitForResponse(response => response.url().endsWith('/runtime/restart'))
  await a.getByRole('button', { name: 'Restart', exact: true }).click()
  expect((await restarted).ok()).toBeTruthy()
  app = await open(a, first)
  await app.getByRole('link', { name: 'Inventory', exact: true }).click()
  await expect(app.getByText(item, { exact: true })).toBeVisible()
  await app.close()

  const b = await install(second)
  app = await open(b, second)
  expect(new URL(app.url()).origin).not.toBe(aOrigin)
  await app.getByRole('link', { name: 'Inventory', exact: true }).click()
  await expect(app.getByText('No items yet', { exact: true })).toBeVisible()
  await app.close()

  await b.getByText('Instance details', { exact: true }).click()
  await b.getByText('Advanced', { exact: true }).click()
  await b.getByRole('button', { name: 'Measure resource usage' }).click()
  await expect(b.getByText(/MiB$/)).toBeVisible()
  for (const width of [375, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  page.once('dialog', dialog => dialog.accept())
  await b.getByRole('button', { name: 'Remove instance' }).click()
  await expect(b).toHaveCount(0, { timeout: 18_000 })
})
