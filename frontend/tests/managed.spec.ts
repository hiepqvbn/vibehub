import { expect, test, type Locator } from '@playwright/test'

test.use({ actionTimeout: 10_000 })

test('the operator installs from Studio and Explore and keeps independent Inventory instances', async ({ page, context }) => {
  test.skip(!process.env.VIBEHUB_TEST_IMAGE, 'Set VIBEHUB_TEST_IMAGE to exercise the real local package.')
  test.setTimeout(120_000)
  await page.goto('/my-apps')
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
  await page.getByLabel('Username').fill('browser-admin')
  await page.getByLabel('Password', { exact: true }).fill(process.env.VIBEHUB_TEST_PASSWORD ?? '')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/my-apps$/)

  const packages = page.getByRole('region', { name: 'Available packages' })
  const cardFor = (name: string) => page.getByRole('article').filter({
    has: page.getByRole('button', { name: 'Actions for ' + name, exact: true }),
  })

  async function install(name: string) {
    await packages.getByRole('button', { name: 'Install Inventory', exact: true }).click()
    await packages.getByLabel('Instance name (optional)').fill(name)
    await packages.getByRole('button', { name: 'Install', exact: true }).click()
    const card = cardFor(name)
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

  async function action(card: Locator, name: string, label: string) {
    await card.getByRole('button', { name: 'Actions for ' + name, exact: true }).click()
    await card.getByRole('button', { name: label, exact: true }).click()
  }

  const first = 'Browser Inventory A'
  const second = 'Browser Inventory B'
  const item = 'Fictional blue reading lamp'
  await page.setViewportSize({ width: 390, height: 850 })
  await expect(page.getByRole('region', { name: 'Available packages' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Add App' }).click()
  await page.getByRole('link', { name: /Install from Studio/ }).click()
  await page.getByRole('link', { name: 'Available packages' }).click()
  await expect(packages.getByRole('button', { name: 'Install Inventory' })).toBeVisible()
  await page.getByRole('link', { name: 'Studio', exact: true }).click()
  await page.getByRole('link', { name: 'Inventory', exact: true }).click()
  await page.getByRole('link', { name: 'Install privately' }).click()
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

  // Publish only the isolated test catalog's fixture so Explore can open the installed copy.
  const api = '/api/v1'
  const headers = { 'X-VibeHub-Request': '1' }
  const drafts = await (await page.request.get(api + '/manage/apps')).json()
  const inventory = drafts.find((listing: { slug: string }) => listing.slug === 'inventory')
  const path = api + '/manage/apps/' + inventory.id
  const edited = await page.request.put(path, { headers, data: {
    revision: (await (await page.request.get(path)).json()).revision,
    name: inventory.name, category_id: inventory.category.id, short_description: inventory.short_description,
    description: 'A fixture for testing local Inventory installations.', problem_statement: 'Track belongings.',
    privacy_information: 'Entries are stored in this installation.', version: '1.2.0', license: 'MIT',
    platforms: ['web'], links: { live: 'https://inventory.example.org' },
  } })
  expect(edited.ok()).toBeTruthy()
  const submitted = await page.request.post(path + '/transition', { headers, data: {
    action: 'submit', revision: (await edited.json()).revision,
  } })
  expect(submitted.ok()).toBeTruthy()
  const approved = await page.request.post(api + '/admin/apps/' + inventory.id + '/transition', { headers, data: {
    action: 'publish', revision: (await submitted.json()).revision,
  } })
  expect(approved.ok()).toBeTruthy()

  await action(a, first, 'Stop')
  await expect(a.getByText('Stopped', { exact: true })).toBeVisible({ timeout: 18_000 })
  await expect(a.getByRole('button', { name: 'Start ' + first })).toBeEnabled()
  await page.goto('/apps/inventory')
  await page.getByRole('button', { name: 'Start ' + first }).click()
  await expect(page.getByRole('button', { name: 'Open ' + first })).toBeEnabled({ timeout: 35_000 })
  app = await open(page.getByRole('main'), first)
  await app.getByRole('link', { name: 'Inventory', exact: true }).click()
  await expect(app.getByText(item, { exact: true })).toBeVisible()
  await app.close()

  await page.getByRole('link', { name: 'Install another copy' }).click()
  const b = await install(second)
  app = await open(b, second)
  expect(new URL(app.url()).origin).not.toBe(aOrigin)
  await app.getByRole('link', { name: 'Inventory', exact: true }).click()
  await expect(app.getByText('No items yet', { exact: true })).toBeVisible()
  await app.close()

  const restarted = page.waitForResponse(response => response.url().endsWith('/runtime/restart'))
  await action(a, first, 'Restart')
  expect((await restarted).ok()).toBeTruthy()
  await action(b, second, 'Advanced information')
  await b.getByRole('button', { name: 'Measure resource usage' }).click()
  await expect(b.getByText(/MiB$/)).toBeVisible()
  for (const width of [375, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  page.once('dialog', dialog => dialog.accept())
  await action(b, second, 'Remove instance')
  await expect(b).toHaveCount(0, { timeout: 18_000 })
})
