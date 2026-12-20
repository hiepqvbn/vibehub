import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const password = process.env.VIBEHUB_TEST_PASSWORD ?? ''
const username = 'browser-admin'
const API = '/api/v1'
const write = { 'X-VibeHub-Request': '1' }
const screenshotUrl = 'https://images.example.org/calendar.webp'
const screenshotFile = { path: 'public/everyday-apps.webp', contentType: 'image/webp' }

async function signIn(page: Page) {
  await page.goto('/sign-in')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Manage applications' })).toBeVisible()
}

async function publishedFixture(request: APIRequestContext, name: string) {
  const login = await request.post(`${API}/auth/login`, { data: { username, password }, headers: write })
  expect(login.ok()).toBeTruthy()
  const catalog = await (await request.get(`${API}/catalog`)).json()
  const category = catalog.categories.find((item: { slug: string }) => item.slug === 'productivity')
  const created = await request.post(`${API}/manage/apps`, {
    headers: write,
    data: {
      name, category_id: category.id, short_description: 'Plan the errands you need to run this week.',
      description: 'A simple weekly outline.', problem_statement: 'Keep track of your errands.',
      privacy_information: 'Entries are stored on the device.', version: '1.0', license: 'MIT',
      platforms: ['web'], links: { live: 'https://planner.example.org' },
    },
  })
  expect(created.status()).toBe(201)
  const draft = await created.json()
  const published = await request.post(`${API}/manage/apps/${draft.id}/transition`, {
    headers: write, data: { revision: draft.revision, action: 'publish' },
  })
  expect(published.ok()).toBeTruthy()
  return draft.slug as string
}

test('an admin can edit a draft and publish it; a guest can find, open, share and save it', async ({ page, browser }) => {
  const errors: string[] = []
  const watch = (tab: Page) => {
    tab.on('pageerror', error => errors.push(error.message))
    tab.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
  }
  watch(page)
  await page.route(screenshotUrl, route => route.fulfill(screenshotFile))
  await signIn(page)
  await expect(page.getByRole('link', { name: 'Inventory', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Add application' }).click()
  await page.getByLabel('App name').fill('Household Calendar')
  await page.getByLabel('Short description').fill('Plan appointments and family routines in one place.')
  await page.getByRole('combobox', { name: 'Category', exact: true }).selectOption({ label: 'Home & Family' })
  await page.getByLabel('Overview').fill('A small calendar for everyday appointments.')
  await page.getByLabel('What problem does it solve?').fill('Remember appointments across your household.')
  await page.getByLabel('Key features').fill('Plan family appointments\nKeep a weekly view')
  await page.getByRole('checkbox', { name: 'Web', exact: true }).check()
  await page.getByLabel('Live app URL').fill('https://calendar.example.org')
  await page.getByLabel('GitHub repository URL').fill('https://github.com/example-org/calendar')
  await page.getByLabel('GitHub release URL').fill('https://github.com/example-org/calendar/releases/latest')
  await page.getByLabel('Installation instructions').fill('Download the release and follow the repository setup guide.')
  await page.getByLabel('Data storage & privacy').fill('Entries stay in your browser.')
  await page.getByLabel('Version', { exact: true }).fill('1.0')
  await page.getByLabel('License', { exact: true }).fill('MIT')
  await page.getByRole('button', { name: 'Add screenshot' }).click()
  await page.getByLabel('Screenshot 1 URL').fill(screenshotUrl)
  await page.getByLabel('Image description').fill('Sample calendar screenshot')
  await page.getByLabel('Tags', { exact: false }).fill('Planning, Calendar')
  await page.getByLabel('Search phrases').fill('lịch gia đình\nFamily appointments')
  await page.getByRole('button', { name: 'Save draft', exact: true }).first().click()
  await expect(page.getByRole('heading', { name: 'Household Calendar', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Preview listing' }).click()
  await expect(page.getByText('Listing preview', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Household Calendar', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Back to editor' }).click()
  await page.getByLabel('Version', { exact: true }).fill('1.1')
  await page.getByRole('button', { name: 'Save changes', exact: true }).first().click()
  await expect(page.getByText('Changes saved.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Publish', exact: true }).click()
  await expect(page.getByText('Application published.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Feature app', exact: true }).click()
  await expect(page.getByText('Application featured.', { exact: true })).toBeVisible()

  const guest = await browser.newContext({ permissions: ['clipboard-read', 'clipboard-write'] })
  try {
    await guest.route(screenshotUrl, route => route.fulfill(screenshotFile))
    const tab = await guest.newPage()
    watch(tab)
    await tab.goto('/')
    await expect(tab.getByRole('link', { name: 'Household Calendar', exact: true })).toBeVisible()
    await tab.getByRole('searchbox', { name: 'Search apps' }).fill('lich gia dinh')
    await tab.getByRole('button', { name: 'Search', exact: true }).click()
    await tab.getByRole('combobox', { name: 'Category', exact: true }).selectOption({ label: 'Home & Family' })
    await tab.getByRole('combobox', { name: 'Tag', exact: true }).selectOption({ label: 'Calendar' })
    await tab.getByRole('combobox', { name: 'How to use it', exact: true }).selectOption({ label: 'Download' })
    await tab.getByRole('combobox', { name: 'Platform', exact: true }).selectOption({ label: 'Web' })
    expect(new URL(tab.url()).searchParams.get('q')).toBe('lich gia dinh')
    expect(new URL(tab.url()).searchParams.get('category')).toBe('home-family')
    await expect(tab.getByText('1 app for', { exact: false })).toBeVisible()
    await tab.getByRole('link', { name: 'Household Calendar', exact: true }).click()
    await expect(tab).toHaveURL(/\/apps\/household-calendar$/)
    await expect(tab.getByRole('link', { name: 'Open app' })).toHaveAttribute('href', 'https://calendar.example.org/')
    await expect(tab.getByRole('link', { name: 'Download' })).toHaveAttribute('href', /github\.com\/example-org\/calendar\/releases/)
    await expect(tab.getByRole('img', { name: 'Sample calendar screenshot' })).toBeVisible()
    await tab.getByRole('link', { name: 'Self-host', exact: true }).click()
    await expect(tab.getByText('Download the release and follow the repository setup guide.')).toBeVisible()
    await tab.getByText('App information', { exact: true }).click()
    await expect(tab.getByText('1.1', { exact: true })).toBeVisible()
    await tab.getByRole('button', { name: 'Copy share link' }).click()
    await expect(tab.getByRole('button', { name: 'Link copied' })).toBeVisible()
    expect(await tab.evaluate(() => navigator.clipboard.readText())).toMatch(/\/apps\/household-calendar$/)
    await tab.getByRole('button', { name: 'Save Household Calendar' }).click()
    await tab.reload()
    await expect(tab.getByRole('button', { name: 'Remove Household Calendar from saved apps' })).toHaveAttribute('aria-pressed', 'true')
    await tab.getByRole('link', { name: 'Saved', exact: true }).click()
    await expect(tab.getByRole('link', { name: 'Household Calendar', exact: true })).toBeVisible()
    await expect(tab.getByRole('link', { name: 'Sign in', exact: true }).first()).toBeVisible()
  } finally {
    await guest.close()
  }
  expect(errors).toEqual([])
})

test('public pages stay within the viewport at iPhone, tablet, and desktop widths', async ({ page, request }) => {
  const slug = await publishedFixture(request, 'Weekly Errands')
  for (const width of [375, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    for (const [path, heading] of [
      ['/', 'Find an app that fits your life.'],
      ['/explore', 'Explore apps'],
      [`/apps/${slug}`, 'Weekly Errands'],
      ['/saved', 'Saved apps'],
    ]) {
      await page.goto(path)
      await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
        { message: `Layout fits ${path} at ${width}px` },
      ).toBe(true)
    }
  }
})

test('admin can add categories and invite or disable regular test users', async ({ page }) => {
  await signIn(page)
  await page.getByRole('link', { name: 'Categories', exact: true }).click()
  await page.getByLabel('Name', { exact: true }).fill('Pets')
  await page.getByLabel('Short description').fill('Care and routines for pets')
  await page.getByRole('button', { name: 'Add category' }).click()
  await expect(page.getByRole('button', { name: 'Edit Pets' })).toBeVisible()
  await page.getByRole('link', { name: 'Account access' }).click()
  await page.getByLabel('Display name').fill('Trusted Test User')
  await page.getByLabel('Username').fill('trusted-test')
  await expect(page.getByLabel('Initial password')).toHaveAttribute('minlength', '1')
  await page.getByLabel('Initial password').fill('x')
  await expect(page.getByRole('combobox', { name: 'Role' })).toHaveValue('user')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('button', { name: 'Disable access' })).toBeVisible()
  await page.getByRole('button', { name: 'Disable access' }).click()
  await expect(page.getByText('Account access disabled.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Enable access' })).toBeVisible()
})

test('My Apps connects, launches and manages private shortcuts on desktop and mobile', async ({ page, context, request, browser }) => {
  const slug = await publishedFixture(request, 'Catalog Shortcut Test')
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  const invite = await request.post(`${API}/admin/accounts`, {
    headers: write, data: { username: 'launcher-user', display_name: 'Launcher Test User', password, role: 'user' },
  })
  expect(invite.status()).toBe(201)
  await page.goto('/my-apps')
  await expect(page.getByRole('heading', { name: 'Sign in to continue' })).toBeVisible()
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/my-apps$/)

  await page.setViewportSize({ width: 390, height: 850 })
  await page.getByRole('link', { name: 'Add App', exact: true }).click()
  await page.getByLabel('App name', { exact: true }).fill('Personal Library')
  await page.getByLabel('App URL', { exact: true }).fill('http://localhost:9180')
  await expect(page.getByText('Localhost and loopback addresses refer to the device opening the link.')).toBeVisible()
  await page.getByText('Icon and optional details', { exact: true }).click()
  await page.getByRole('combobox', { name: 'Icon' }).selectOption('box')
  await page.getByRole('combobox', { name: 'Color' }).selectOption('mint')
  await page.getByLabel('Location', { exact: true }).fill('Home lab')
  await page.getByLabel('Description', { exact: true }).fill('Keep books and notes handy.')
  await assertFits(page)
  const screenshots = process.env.VIBEHUB_TEST_SCREENSHOTS
  if (screenshots) await page.screenshot({ path: `${screenshots}/connect-mobile.png`, fullPage: true })
  await page.getByRole('button', { name: 'Add App', exact: true }).click()
  await page.getByRole('button', { name: 'Pin Personal Library' }).click()
  await expect(page.getByRole('region', { name: 'Pinned' }).getByRole('heading', { name: 'Personal Library' })).toBeVisible()

  let referrer: string | undefined
  await context.route('http://localhost:9180/', async route => {
    referrer = (await route.request().allHeaders()).referer
    await route.fulfill({ status: 200, contentType: 'text/html', body: '<h1>Test Library</h1>' })
  })
  const [tab] = await Promise.all([
    context.waitForEvent('page'), page.getByRole('button', { name: 'Open Personal Library' }).click(),
  ])
  await expect(tab.getByRole('heading', { name: 'Test Library' })).toBeVisible()
  expect(await tab.evaluate(() => window.opener)).toBeNull()
  expect(referrer).toBeUndefined()
  await tab.close()
  await page.getByRole('button', { name: 'Actions for Personal Library' }).click()
  await page.getByRole('link', { name: 'Edit', exact: true }).click()
  await page.getByLabel('App name', { exact: true }).fill('Family Library')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByRole('heading', { name: 'Family Library' })).toBeVisible()

  await page.goto(`/apps/${slug}`)
  await page.getByRole('link', { name: 'Add to My Apps' }).click()
  await expect(page.getByLabel('App name')).toHaveValue('Catalog Shortcut Test')
  await expect(page.getByLabel('App URL')).toHaveValue('')
  await page.getByRole('button', { name: 'Use public website' }).click()
  await expect(page.getByLabel('App URL')).toHaveValue('https://planner.example.org/')
  await page.getByRole('button', { name: 'Add App', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Catalog Shortcut Test' })).toBeVisible()
  for (const width of [375, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    await assertFits(page)
    if (screenshots && (width === 390 || width === 1440)) {
      await page.screenshot({ path: `${screenshots}/my-apps-${width}.png`, fullPage: true })
    }
  }
  await page.reload()
  await expect(page.getByRole('region', { name: 'Pinned' }).getByRole('heading', { name: 'Family Library' })).toBeVisible()

  const other = await browser.newContext()
  try {
    const second = await other.newPage()
    await second.goto('/my-apps')
    await second.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
    await second.getByLabel('Username').fill('launcher-user')
    await second.getByLabel('Password', { exact: true }).fill(password)
    await second.getByRole('button', { name: 'Sign in', exact: true }).click()
    await expect(second.getByRole('heading', { name: 'Connect your first app' })).toBeVisible()
  } finally {
    await other.close()
  }
  await page.getByRole('button', { name: 'Unpin Family Library', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Pin Family Library', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Actions for Family Library' }).click()
  page.once('dialog', async dialog => {
    expect(dialog.message()).toContain('only removes the shortcut')
    await dialog.accept()
  })
  await page.getByRole('button', { name: 'Remove from My Apps' }).click()
  await expect(page.getByRole('heading', { name: 'Family Library' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Account', exact: true }).first().click()
  const preference = page.getByRole('checkbox', { name: 'Open My Apps after signing in' })
  await preference.click()
  await expect(page.getByText('Preference saved.')).toBeVisible()
  await expect(preference).toBeChecked()
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await page.goto('/sign-in')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/my-apps$/)
  expect(errors).toEqual([])
})

async function assertFits(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
}
