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
  await expect(page.getByRole('heading', { name: 'Overview', exact: true })).toBeVisible()
}

async function join(page: Page, account: string) {
  await expect(page.getByRole('heading', { name: 'Sign up', exact: true })).toBeVisible()
  await page.getByLabel('Username').fill(account)
  await page.getByLabel('Display name').fill(account)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill(password)
  await page.getByRole('button', { name: 'Sign up', exact: true }).click()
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
  const submitted = await request.post(`${API}/manage/apps/${draft.id}/transition`, {
    headers: write, data: { revision: draft.revision, action: 'submit' },
  })
  expect(submitted.ok()).toBeTruthy()
  const pending = await submitted.json()
  const published = await request.post(`${API}/admin/apps/${draft.id}/transition`, {
    headers: write, data: { revision: pending.revision, action: 'publish' },
  })
  expect(published.ok()).toBeTruthy()
  return draft.slug as string
}

test('an admin publishes from review and a guest discovers, shares, and saves after joining', async ({ page, browser }) => {
  const errors: string[] = []
  const watch = (tab: Page) => {
    tab.on('pageerror', error => errors.push(error.message))
    tab.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
  }
  watch(page)
  await page.route(screenshotUrl, route => route.fulfill(screenshotFile))
  await signIn(page)
  await page.getByRole('link', { name: 'Switch to Viber View' }).click()
  await page.getByRole('link', { name: 'Studio', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'VibeHub Studio' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Inventory', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Create application' }).click()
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
  await page.getByRole('button', { name: 'Submit for review', exact: true }).click()
  await expect(page.getByText('Submitted for review.', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Open Admin Console' }).click()
  await page.getByRole('link', { name: 'Review queue' }).click()
  await page.getByRole('link', { name: 'Household Calendar', exact: true }).click()
  await page.getByRole('button', { name: 'Approve and publish' }).click()
  await expect(page.getByText('Application published.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Feature app', exact: true }).click()
  await expect(page.getByText('Application featured.', { exact: true })).toBeVisible()

  const guest = await browser.newContext({ permissions: ['clipboard-read', 'clipboard-write'] })
  try {
    await guest.route(screenshotUrl, route => route.fulfill(screenshotFile))
    await guest.route('https://calendar.example.org/', route => route.fulfill({
      status: 200, contentType: 'text/html', body: '<h1>Public calendar</h1>',
    }))
    const tab = await guest.newPage()
    watch(tab)
    await tab.goto('/')
    const guestNav = tab.getByRole('navigation', { name: 'Main navigation' })
    await expect(guestNav.getByRole('link')).toHaveText(['Home', 'Explore', 'Sign in', 'Sign up'])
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
    await expect(tab.getByRole('link', { name: 'GitHub', exact: true })).toHaveAttribute('href', /github\.com\/example-org\/calendar/)
    const [external] = await Promise.all([
      guest.waitForEvent('page'), tab.getByRole('link', { name: 'Open app' }).click(),
    ])
    await expect(external.getByRole('heading', { name: 'Public calendar' })).toBeVisible()
    await external.close()
    await expect(tab.getByRole('img', { name: 'Sample calendar screenshot' })).toBeVisible()
    await tab.getByRole('link', { name: 'Self-host', exact: true }).click()
    await expect(tab.getByText('Download the release and follow the repository setup guide.')).toBeVisible()
    await tab.getByText('App information', { exact: true }).click()
    await expect(tab.getByText('1.1', { exact: true })).toBeVisible()
    await tab.getByRole('button', { name: 'Copy share link' }).click()
    await expect(tab.getByRole('button', { name: 'Link copied' })).toBeVisible()
    expect(await tab.evaluate(() => navigator.clipboard.readText())).toMatch(/\/apps\/household-calendar$/)
    await tab.getByRole('link', { name: 'Sign in to save Household Calendar' }).click()
    await expect(tab.getByText('Sign in to save Household Calendar.', { exact: true })).toBeVisible()
    await tab.getByRole('main').getByRole('link', { name: 'Sign up' }).click()
    await join(tab, 'calendar-viber')
    await expect(tab).toHaveURL(/\/apps\/household-calendar$/)
    await expect(guestNav.getByRole('link')).toHaveText(['Home', 'Explore', 'My Apps', 'Saved', 'Studio', 'Account'])
    await tab.getByRole('button', { name: 'Save Household Calendar' }).click()
    await expect(tab.getByRole('button', { name: 'Remove Household Calendar from saved apps' })).toBeVisible()
    await tab.reload()
    await expect(tab.getByRole('button', { name: 'Remove Household Calendar from saved apps' })).toHaveAttribute('aria-pressed', 'true')
    await tab.getByRole('link', { name: 'Saved', exact: true }).click()
    await expect(tab.getByRole('link', { name: 'Household Calendar', exact: true })).toBeVisible()
    await tab.getByRole('button', { name: 'Remove Household Calendar from saved apps' }).click()
    await expect(tab.getByRole('heading', { name: 'Save something for later' })).toBeVisible()
    await tab.evaluate(() => localStorage.setItem('vibehub.saved.v1', JSON.stringify(['household-calendar', 'missing'])))
    await tab.reload()
    await expect(tab.getByRole('heading', { name: 'Save something for later' })).toBeVisible()
    await tab.getByRole('button', { name: 'Import browser bookmarks' }).click()
    await expect(tab.getByRole('link', { name: 'Household Calendar', exact: true })).toBeVisible()
    await expect(tab.getByRole('button', { name: 'Import browser bookmarks' })).toHaveCount(0)
    expect(await tab.evaluate(() => localStorage.getItem('vibehub.saved.v1'))).toBeNull()
  } finally {
    await guest.close()
  }
  expect(errors).toEqual([])
})

test('public pages stay within the viewport at iPhone, tablet, and desktop widths', async ({ page, request }) => {
  const slug = await publishedFixture(request, 'Weekly Errands')
  for (const width of [320, 375, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    for (const [path, heading] of [
      ['/', 'Find an app that fits your life.'],
      ['/explore', 'Explore apps'],
      [`/apps/${slug}`, 'Weekly Errands'],
      ['/saved', 'Sign in to continue'],
      ['/sign-up', 'Sign up'],
    ]) {
      await page.goto(path)
      await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
        { message: `Layout fits ${path} at ${width}px` },
      ).toBe(true)
    }
  }
})

test('admin can manage categories, Vibers, and read operational settings', async ({ page }) => {
  await signIn(page)
  await page.getByRole('link', { name: 'Categories', exact: true }).click()
  await page.getByLabel('Name', { exact: true }).fill('Pets')
  await page.getByLabel('Short description').fill('Care and routines for pets')
  await page.getByRole('button', { name: 'Add category' }).click()
  await expect(page.getByRole('button', { name: 'Edit Pets' })).toBeVisible()
  await page.getByRole('link', { name: 'Vibers', exact: true }).click()
  await page.getByLabel('Display name').fill('Trusted Test User')
  await page.getByLabel('Username').fill('trusted-test')
  await expect(page.getByLabel('Initial password')).toHaveAttribute('minlength', '1')
  await page.getByLabel('Initial password').fill('x')
  await expect(page.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('user')
  await page.getByRole('button', { name: 'Create account' }).click()
  const row = page.getByRole('listitem').filter({ hasText: '@trusted-test' })
  await row.getByRole('button', { name: 'Disable access' }).click()
  await expect(page.getByText('Account access disabled.', { exact: true })).toBeVisible()
  await expect(row.getByRole('button', { name: 'Enable access' })).toBeVisible()
  await expect(page.getByRole('listitem').filter({ hasText: '@browser-admin' }).getByRole('button', { name: 'Disable access' })).toBeDisabled()
  const adminNav = page.getByRole('navigation', { name: 'Admin sections' })
  await page.setViewportSize({ width: 390, height: 850 })
  for (const label of ['Packages', 'Infrastructure', 'Settings']) {
    await adminNav.getByRole('link', { name: label, exact: true }).click()
    await expect(page.getByRole('heading', { name: label, exact: true })).toBeVisible()
    await assertFits(page)
  }
  await expect(page.getByText('Self-registration', { exact: true })).toBeVisible()
  await expect(page.getByText('Loopback only', { exact: true })).toBeVisible()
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
  await expect(page.getByRole('link', { name: /Browse applications/ })).toHaveAttribute('href', '/explore')
  await expect(page.getByRole('link', { name: /Install from Studio/ })).toHaveAttribute('href', '/my-apps/install-from-studio')
  await page.getByRole('link', { name: /Add shortcut/ }).click()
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
  await page.getByRole('link', { name: 'Add shortcut', exact: true }).click()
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
    await expect(second.getByRole('heading', { name: 'Add your first app' })).toBeVisible()
  } finally {
    await other.close()
  }
  await page.getByRole('button', { name: 'Unpin Family Library', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Pin Family Library', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Actions for Family Library' }).click()
  page.once('dialog', async dialog => {
    expect(dialog.message()).toContain('Remove this shortcut')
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
  await page.request.patch(`${API}/auth/me`, { headers: write, data: { start_in_my_apps: false } })
  expect(errors).toEqual([])
})

async function assertFits(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
}

test('a Viber can import a private draft and receive review feedback through Studio', async ({ page, browser }) => {
  await page.setViewportSize({ width: 390, height: 850 })
  await page.goto('/studio/apps/new')
  await page.getByRole('main').getByRole('link', { name: 'Sign up' }).click()
  await join(page, 'studio-viber')
  await expect(page).toHaveURL(/\/studio\/apps\/new$/)
  await page.getByText('Import listing metadata', { exact: true }).click()
  await page.getByLabel('Listing metadata (JSON)').fill(JSON.stringify({
    name: 'Private Study Notes', links: { repository: 'https://github.com/example-org/notes' },
  }))
  await page.getByRole('button', { name: 'Import as private draft' }).click()
  await expect(page.getByRole('heading', { name: 'Private Study Notes' })).toBeVisible()
  const draftUrl = page.url()
  const appId = new URL(draftUrl).pathname.split('/').at(-1)
  await expect(page.getByLabel('License', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('GitHub repository URL')).toHaveValue('https://github.com/example-org/notes')
  await assertFits(page)
  await page.goto('/admin')
  await expect(page.getByRole('heading', { name: 'Admin access required' })).toBeVisible()
  await page.goto(draftUrl)

  const staff = await browser.newContext()
  try {
    const administrator = await staff.newPage()
    await signIn(administrator)
    expect((await administrator.request.get(`${API}/admin/apps/${appId}`)).status()).toBe(404)
    await administrator.getByRole('link', { name: 'Switch to Viber View' }).click()
    await administrator.getByRole('link', { name: 'Studio', exact: true }).click()
    await expect(administrator.getByRole('link', { name: 'Private Study Notes', exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Submit for review' })).toBeVisible()
    await page.getByRole('button', { name: 'Submit for review' }).click()
    await expect(page.getByRole('alert')).toContainText('Complete the following')

    await page.getByLabel('Short description').fill('Write study notes and review them later.')
    await page.getByRole('combobox', { name: 'Category', exact: true }).selectOption({ label: 'Learning' })
    await page.getByLabel('Overview').fill('A simple notebook for study sessions.')
    await page.getByLabel('What problem does it solve?').fill('Keep study notes together.')
    await page.getByRole('checkbox', { name: 'Web', exact: true }).check()
    await page.getByLabel('Live app URL').fill('https://notes.example.org')
    await page.getByLabel('Data storage & privacy').fill('Notes stay in browser storage.')
    await page.getByLabel('Version', { exact: true }).fill('1.0')
    await page.getByLabel('License', { exact: true }).fill('MIT')
    await page.getByRole('button', { name: 'Save changes' }).click()
    await page.getByRole('button', { name: 'Submit for review' }).click()
    await expect(page.getByText('Submitted for review.', { exact: true })).toBeVisible()
    await administrator.getByRole('link', { name: 'Open Admin Console' }).click()
    await administrator.getByRole('link', { name: 'Review queue' }).click()
    await administrator.getByRole('link', { name: 'Private Study Notes', exact: true }).click()
    await administrator.getByRole('button', { name: 'Reject', exact: true }).click()
    await administrator.getByLabel('Review feedback').fill('Please verify the setup guide link.')
    await administrator.getByRole('button', { name: 'Reject submission' }).click()
    await expect(administrator.getByText('Submission rejected.', { exact: true })).toBeVisible()
    await page.reload()
    await expect(page.getByText('Please verify the setup guide link.')).toBeVisible()
    expect((await page.request.get(`${API}/apps/private-study-notes`)).status()).toBe(404)
  } finally {
    await staff.close()
  }
})
