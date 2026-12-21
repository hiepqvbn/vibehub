import { expect, test } from '@playwright/test'
import type { InstallOptions, LocalPackageReview, ManagedApp, PackageConsoleData, PackageRelease } from '../src/api/contracts'

test('the operator reviews a prepared creator build and confirms its current exact images', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  const headers = { 'X-VibeHub-Request': '1' }
  const login = await page.request.post('/api/v1/auth/login', {
    headers, data: { username: 'browser-admin', password: process.env.VIBEHUB_TEST_PASSWORD },
  })
  expect(login.ok()).toBeTruthy()
  const created = await page.request.post('/api/v1/manage/apps', { headers, data: { name: 'Prepared Build Test' } })
  expect(created.status()).toBe(201)
  const listing: ManagedApp = await created.json()

  const url = 'https://github.com/example-org/journal'
  const commit = 'c'.repeat(40)
  const digest = (char: string) => 'sha256:' + char.repeat(64)
  const manifest: LocalPackageReview['manifest'] = {
    spec_version: '0.1', app: { id: 'org.example.journal', name: 'Journal', version: '2.3.0' },
    package: { architectures: ['arm64'] }, http: { internal_port: 7419, health_path: '/readyz' },
    storage: [{ name: 'journal', path: '/var/journal/entries' }], configuration: [],
    network: { ingress: 'loopback', egress: 'deny' }, authentication: { mode: 'none' },
  }
  const artifact = { id: 18, architecture: 'arm64' as const, digest: digest('d') }
  const release: PackageRelease = {
    source: { repository_url: url, commit, profile: 'local', manifest_digest: digest('4'), build_issue: null },
    manifest, build: { status: 'artifact_ready', run_id: 17, artifacts: [artifact] }, stage: null, status: 'awaiting_image',
  }
  const id = 'c88ceb02-e7dc-4a18-b650-95d533dd1290'
  const snapshot: LocalPackageReview = {
    id, manifest, profile: 'local', architecture: 'arm64', user: '10021:10021', manifest_digest: digest('4'),
    image_id: digest('1'), relay_image_id: digest('2'), review_token: digest('3'),
    creator_build: { application_id: listing.id, commit, repository_url: url, run_id: 17, artifact_id: 18, artifact_digest: artifact.digest },
  }
  const target = { id: listing.id, name: listing.name, status: listing.status }
  const options: InstallOptions = {
    enabled: true, gui_approval: true, reason: null, availability: { available: true, architecture: 'arm64', reason: null },
    approved_packages: null, application: null, installable_applications: [], packages: [], instances: [],
  }
  let attempts = 0
  await page.route(`**/api/v1/manage/apps/${listing.id}`, route =>
    route.fulfill({ json: { ...listing, package_release: release } }))
  await page.route('**/api/v1/me/apps/packages?application_id=*', route => route.fulfill({ json: options }))
  await page.route('**/api/v1/admin/packages', route => {
    const response: PackageConsoleData = {
      enabled: true, reason: null, gui_approval: true, applications: [target], packages: [],
      candidates: attempts < 2 ? [{ id, name: 'Journal', version: '2.3.0', architecture: 'arm64', application: target, can_install: true }] : [],
    }
    return route.fulfill({ json: response })
  })
  await page.route(`**/api/v1/admin/packages/candidates/${id}`, route => route.fulfill({ json: snapshot }))
  await page.route(`**/api/v1/admin/packages/candidates/${id}/approve`, route => {
    expect(route.request().postDataJSON()).toEqual({ confirmed: true, review_token: snapshot.review_token })
    attempts++
    if (attempts === 1) {
      snapshot.review_token = digest('5')
      return route.fulfill({ status: 409, json: { detail: 'The prepared package changed. Review the manifest and exact images again.' } })
    }
    return route.fulfill({ json: snapshot })
  })

  await page.setViewportSize({ width: 390, height: 850 })
  await page.goto(`/studio/apps/${listing.id}`)
  await page.getByText('Prepare for browser review', { exact: true }).click()
  await page.getByRole('button', { name: 'Copy preparation command' }).click()
  await expect(page.getByText('Copied to clipboard.')).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    `../.venv/bin/python -m runtime_agent stage-package ${listing.slug} /path/to/artifact.zip --relay-base REVIEWED_RELAY_IMAGE`,
  )
  await page.getByRole('link', { name: 'Review prepared build', exact: true }).click()
  const queue = page.getByRole('region', { name: 'Prepared packages' })
  await queue.getByRole('button', { name: 'Review prepared build' }).click()
  await expect(queue.getByRole('link', { name: commit })).toHaveAttribute('href', `${url}/commit/${commit}`)
  await expect(queue.getByText(snapshot.image_id, { exact: true })).toBeVisible()
  await expect(queue.getByText(snapshot.relay_image_id, { exact: true })).toBeVisible()
  const approve = queue.getByRole('button', { name: 'Approve for this listing' })
  await expect(approve).toBeDisabled()
  expect(attempts).toBe(0)
  for (const width of [320, 768, 1440]) {
    await page.setViewportSize({ width, height: 850 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  const confirm = queue.getByRole('checkbox', { name: 'I reviewed this manifest and trust these exact local images.' })
  await confirm.check()
  await approve.click()
  await queue.getByRole('button', { name: 'Review again' }).click()
  await expect(confirm).not.toBeChecked()
  await expect(approve).toBeDisabled()
  await confirm.check()
  await approve.click()
  await expect(page.getByText(`Package approved for ${listing.name}.`)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Install privately' })).toHaveAttribute('href', `/my-apps/install/studio/${listing.id}`)
})
