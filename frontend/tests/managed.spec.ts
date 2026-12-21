import { expect, test, type Locator } from '@playwright/test'

test.use({ actionTimeout: 10_000 })

test('the operator installs from Studio and Explore and keeps independent Inventory instances', async ({ page, context, browser }) => {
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
    await packages.getByLabel('Instance name (optional)').fill(name)
    await packages.getByRole('button', { name: 'Install', exact: true }).click()
    await expect(packages.getByRole('button', { name: 'Open ' + name, exact: true })).toBeEnabled({ timeout: 35_000 })
    await packages.getByRole('link', { name: 'Go to My Apps' }).click()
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
  const repository = 'https://github.com/hiepqvbn/inventory_man'
  if (process.env.VIBEHUB_TEST_INVENTORY_GITHUB) {
    await page.getByRole('link', { name: 'Import application' }).click()
    await page.getByLabel('GitHub repository URL', { exact: true }).fill(repository + '.git/')
    await page.getByText('Advanced options', { exact: true }).click()
    await page.getByLabel('Compatibility profile').selectOption('inventory-v03')
    await page.getByRole('button', { name: 'Preview GitHub import' }).click()
    await expect(page.getByText('Manifest ready for review', { exact: true })).toBeVisible({ timeout: 25_000 })
    await page.getByLabel('Studio listing').selectOption({ label: 'Inventory · Unlinked draft' })
    await page.getByRole('checkbox', { name: 'Update GitHub URL' }).check()
    await page.getByRole('button', { name: 'Link repository and save inspection' }).click()
    await expect(page.getByText('Compatibility report saved.', { exact: true })).toBeVisible()
    await page.getByRole('link', { name: 'Back to applications' }).click()
    await page.getByRole('link', { name: 'Import application' }).click()
    await page.getByLabel('GitHub repository URL', { exact: true }).fill('https://github.com/HIEPQVBN/Inventory_Man/')
    await page.getByText('Advanced options', { exact: true }).click()
    await page.getByLabel('Compatibility profile').selectOption('inventory-v03')
    await page.getByRole('button', { name: 'Preview GitHub import' }).click()
    await expect(page.getByRole('heading', { name: 'Repository already in Studio' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Import as separate application' })).toBeVisible()
    await page.getByRole('button', { name: 'Update existing application', exact: true }).click()
    await expect(page.getByText('Compatibility report saved.', { exact: true })).toBeVisible()
  } else {
    await page.getByRole('link', { name: 'Inventory', exact: true }).click()
  }
  await page.getByRole('link', { name: 'Review packages in Admin Console' }).click()
  await page.getByRole('button', { name: 'Inspect approved package' }).click()
  await expect(page.getByText('local.hiepqvbn.inventory', { exact: true })).toBeVisible()
  await page.getByRole('checkbox', { name: 'I reviewed this package and confirmed it belongs with this listing.' }).check()
  await page.getByRole('button', { name: 'Associate package', exact: true }).click()
  await expect(page.getByText('Package associated with Inventory.', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Switch to Viber View' }).click()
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

  // All publication actions target the temporary test catalog.
  expect((await page.request.get('/api/v1/apps/inventory')).status()).toBe(404)
  await page.getByRole('link', { name: 'Studio', exact: true }).click()
  await page.getByRole('link', { name: 'Inventory', exact: true }).click()
  await page.getByLabel('Overview', { exact: true }).fill('Track personal belongings and purchase history.')
  await page.getByLabel('Data storage & privacy').fill('Entries are stored in this installation.')
  await page.getByLabel('Version', { exact: true }).fill('1.2.0')
  await page.getByLabel('License', { exact: true }).fill('MIT')
  await page.getByLabel('GitHub repository URL').fill(repository)
  await page.getByRole('checkbox', { name: 'Web', exact: true }).check()
  await page.getByRole('button', { name: 'Save changes', exact: true }).click()
  await expect(page.getByText('Changes saved.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Submit for review' }).click()
  await expect(page.getByText('Listing review · In review')).toBeVisible()
  await page.getByRole('link', { name: 'Open Admin Console' }).click()
  await page.getByRole('link', { name: 'Review queue', exact: true }).click()
  await page.getByRole('link', { name: 'Inventory', exact: true }).click()
  await page.getByRole('button', { name: 'Approve and publish' }).click()
  await expect(page.getByText('Application published.', { exact: true })).toBeVisible()
  const guest = await browser.newPage()
  await guest.goto(new URL('/apps/inventory', page.url()).href)
  await expect(guest.getByRole('link', { name: 'GitHub', exact: true })).toHaveAttribute('href', repository)
  await expect(guest.getByRole('link', { name: 'Install', exact: true })).toHaveCount(0)
  await expect(guest.getByRole('link', { name: 'Add shortcut' })).toHaveCount(0)
  await guest.close()

  await page.goto('/my-apps')
  await action(a, first, 'Stop')
  await expect(a.getByText('Stopped', { exact: true })).toBeVisible({ timeout: 18_000 })
  await expect(a.getByRole('button', { name: 'Start ' + first })).toBeEnabled()
  await page.getByRole('link', { name: 'Explore', exact: true }).click()
  const installableFilter = page.getByRole('checkbox', { name: 'Installable on this Mac' })
  await installableFilter.click()
  await expect(installableFilter).toBeChecked()
  await page.getByRole('link', { name: 'Inventory', exact: true }).click()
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
  // The My Apps refresh focuses the instance selected by the URL fragment.
  await expect(b).toBeFocused()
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
  await page.getByRole('link', { name: 'Open Admin Console' }).click()
  await page.getByRole('link', { name: 'Packages', exact: true }).click()
  await page.getByRole('button', { name: 'Review prepared package' }).click()
  await expect(page.getByRole('button', { name: 'Approve package', exact: true })).toBeDisabled()
  await page.getByRole('checkbox', { name: 'I reviewed this manifest and trust these exact local images.' }).check()
  await page.getByRole('button', { name: 'Approve package', exact: true }).click()
  await expect(page.getByText('Package approved. You can now associate it with a listing.')).toBeVisible()
})
