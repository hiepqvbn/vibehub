import type {
  Account, AccountInput, AdminOverview, AdminSettings, AppCardData, AppDetailData, AppInput, AppPage, Catalog, Category,
  CategoryInput, ImportField, ImportPreview, ImportSelection, ImportTarget, Infrastructure, InstallInput, InstallOptions,
  InstallTarget, InstanceCardData, InstanceDetail, InstanceInput, LifecycleAction, LocalPackageReview, ManagedApp,
  ManagedCardData, ManifestProfile, ModerationAction, PackageConsoleData, PackageRelease, RegistrationPolicy,
  Role, RuntimeUsage, SessionAccount, SourcePin, StudioAction,
} from './contracts'

const API = '/api/v1'
export const sessionExpiredEvent = 'vibehub:session-expired'

interface ValidationIssue {
  loc: Array<string | number>
  msg: string
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

function messageFor(detail: unknown) {
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return 'VibeHub could not complete the request.'
  return (detail as ValidationIssue[]).map(({ loc, msg }) => {
    const field = loc.filter(part => part !== 'body' && part !== 'query').join(' · ').replaceAll('_', ' ')
    const message = msg.replace(/^Value error, /, '')
    return field ? `${field.charAt(0).toUpperCase()}${field.slice(1)}. ${message}` : message
  }).join('\n')
}

async function request<T>(
  path: string, { method = 'GET', body, signal }: { method?: string; body?: object; signal?: AbortSignal } = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (method !== 'GET') headers['X-VibeHub-Request'] = '1'
  if (body) headers['Content-Type'] = 'application/json'
  const response = await fetch(API + path, {
    method, signal, headers, body: body ? JSON.stringify(body) : undefined, credentials: 'same-origin',
  })
  if (!response.ok) {
    if (response.status === 401 && (path.startsWith('/manage/') || path.startsWith('/admin/')
      || path.startsWith('/me/') || path === '/auth/me')) {
      window.dispatchEvent(new Event(sessionExpiredEvent))
    }
    const data = await response.json().catch(() => null)
    throw new ApiError(response.status, messageFor(data?.detail))
  }
  return response.status === 204 ? undefined as T : response.json()
}

export const api = {
  catalog: (signal?: AbortSignal) => request<Catalog>('/catalog', { signal }),
  apps: (query: URLSearchParams, signal?: AbortSignal) => request<AppPage>(`/apps?${query}`, { signal }),
  app: (slug: string, signal?: AbortSignal) => request<AppDetailData>(`/apps/${encodeURIComponent(slug)}`, { signal }),
  me: (signal?: AbortSignal) => request<SessionAccount | null>('/auth/me', { signal }),
  registration: (signal?: AbortSignal) => request<RegistrationPolicy>('/auth/registration', { signal }),
  register: (body: AccountInput & { confirm_password: string }) => request<SessionAccount>('/auth/register', {
    method: 'POST', body,
  }),
  login: (username: string, password: string) => request<SessionAccount>('/auth/login', {
    method: 'POST', body: { username, password },
  }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  preferences: (start_in_my_apps: boolean) => request<SessionAccount>('/auth/me', {
    method: 'PATCH', body: { start_in_my_apps },
  }),
  myApps: (signal?: AbortSignal) => request<InstanceCardData[]>('/me/apps', { signal }),
  installOptions: (signal?: AbortSignal, target?: InstallTarget) => {
    const query = new URLSearchParams()
    if (target?.slug !== undefined) query.set('application_slug', target.slug)
    if (target?.listingId !== undefined) query.set('application_id', String(target.listingId))
    return request<InstallOptions>('/me/apps/packages' + (query.size ? '?' + query : ''), { signal })
  },
  install: (body: InstallInput) => request<InstanceDetail>('/me/apps/install', { method: 'POST', body }),
  installStatus: (install_key: string, signal?: AbortSignal) =>
    request<InstanceDetail>('/me/apps/install/status', { method: 'POST', body: { install_key }, signal }),
  lifecycle: (id: number, action: LifecycleAction) =>
    request<InstanceDetail>(`/me/apps/${id}/runtime/${action}`, { method: 'POST' }),
  runtimeUsage: (id: number) => request<RuntimeUsage>(`/me/apps/${id}/usage`),
  myApp: (id: string, signal?: AbortSignal) => request<InstanceDetail>(`/me/apps/${encodeURIComponent(id)}`, { signal }),
  connectApp: (body: InstanceInput) => request<InstanceDetail>('/me/apps', { method: 'POST', body }),
  updateConnection: (id: number, body: InstanceInput) => request<InstanceDetail>(`/me/apps/${id}`, { method: 'PUT', body }),
  renameInstallation: (id: number, display_name: string) => request<InstanceCardData>(`/me/apps/${id}/name`, {
    method: 'PATCH', body: { display_name },
  }),
  removeConnection: (id: number) => request<void>(`/me/apps/${id}`, { method: 'DELETE' }),
  pinConnection: (id: number, is_pinned: boolean) => request<InstanceCardData>(`/me/apps/${id}/pin`, {
    method: 'POST', body: { is_pinned },
  }),
  openConnection: (id: number) => request<{ url: string }>(`/me/apps/${id}/open`, { method: 'POST' }),
  saved: (signal?: AbortSignal) => request<AppCardData[]>('/me/saved', { signal }),
  setSaved: (slug: string, saved: boolean) => request<void>(`/me/saved/${encodeURIComponent(slug)}`, {
    method: saved ? 'PUT' : 'DELETE',
  }),
  importSaved: (account_id: number, slugs: string[]) => request<{ imported: number; available: number }>('/me/saved/import', {
    method: 'POST', body: { account_id, slugs },
  }),
  managedApps: (signal?: AbortSignal) => request<ManagedCardData[]>('/manage/apps', { signal }),
  managedApp: (id: string, signal?: AbortSignal) => request<ManagedApp>(`/manage/apps/${encodeURIComponent(id)}`, { signal }),
  createApp: (body: AppInput, selection?: ImportSelection) => request<ManagedApp>('/manage/apps', {
    method: 'POST', body: { ...body, ...selection },
  }),
  importListing: (body: object) => request<ManagedApp>('/manage/apps', { method: 'POST', body }),
  previewGitHubImport: (repository_url: string, profile: ManifestProfile) => request<ImportPreview>('/manage/imports/github', {
    method: 'POST', body: { repository_url, profile },
  }),
  inspectManifest: (content: string, profile: ManifestProfile) => request<ImportPreview>('/manage/imports/manifest', {
    method: 'POST', body: { content, profile },
  }),
  saveApp: (id: number, body: AppInput & { revision: number }) =>
    request<ManagedApp>(`/manage/apps/${id}`, { method: 'PUT', body }),
  applyImport: (id: number, body: { preview_id: string; revision: number; link_repository: boolean; fields: ImportField[] }) =>
    request<ManagedApp>(`/manage/apps/${id}/import`, { method: 'POST', body }),
  trackPackage: (id: number, source: SourcePin) => request<PackageRelease>(`/manage/apps/${id}/package`, {
    method: 'PUT', body: source,
  }),
  refreshPackage: (id: number) => request<PackageRelease>(`/manage/apps/${id}/package/refresh`, { method: 'POST' }),
  transition: (id: number, revision: number, action: StudioAction) =>
    request<ManagedApp>(`/manage/apps/${id}/transition`, { method: 'POST', body: { revision, action } }),
  moderateApps: (signal?: AbortSignal) => request<ManagedCardData[]>('/admin/apps', { signal }),
  moderationApp: (id: string, signal?: AbortSignal) => request<ManagedApp>(`/admin/apps/${encodeURIComponent(id)}`, { signal }),
  editCatalogApp: (id: number, body: AppInput & { revision: number }) =>
    request<ManagedApp>(`/admin/apps/${id}`, { method: 'PUT', body }),
  moderate: (id: number, revision: number, action: ModerationAction, note = '') =>
    request<ManagedApp>(`/admin/apps/${id}/transition`, { method: 'POST', body: { revision, action, note } }),
  feature: (id: number, revision: number, is_featured: boolean) =>
    request<ManagedApp>(`/admin/apps/${id}/featured`, { method: 'PATCH', body: { revision, is_featured } }),
  overview: (signal?: AbortSignal) => request<AdminOverview>('/admin/overview', { signal }),
  adminPackages: (signal?: AbortSignal) => request<PackageConsoleData>('/admin/packages', { signal }),
  inspectPackage: (id: string, candidate: boolean, signal?: AbortSignal) =>
    request<LocalPackageReview>(`/admin/packages/${candidate ? 'candidates/' : ''}${id}`, { signal }),
  approveCandidate: (id: string, review_token: string) =>
    request<LocalPackageReview>(`/admin/packages/candidates/${id}/approve`, {
      method: 'POST', body: { review_token, confirmed: true },
    }),
  associatePackage: (id: string, application_id: number) =>
    request<ImportTarget>(`/admin/packages/${id}/application`, {
      method: 'PUT', body: { application_id, confirmed: true },
    }),
  infrastructure: (signal?: AbortSignal) => request<Infrastructure>('/admin/infrastructure', { signal }),
  adminSettings: (signal?: AbortSignal) => request<AdminSettings>('/admin/settings', { signal }),
  accounts: (signal?: AbortSignal) => request<Account[]>('/admin/accounts', { signal }),
  accountPolicy: (signal?: AbortSignal) => request<{ minimum_length: number }>('/admin/account-policy', { signal }),
  createAccount: (body: AccountInput & { role: Role }) => request<Account>('/admin/accounts', { method: 'POST', body }),
  setAccess: (id: number, is_active: boolean) =>
    request<Account>(`/admin/accounts/${id}`, { method: 'PATCH', body: { is_active } }),
  setRole: (id: number, role: Role) =>
    request<Account>(`/admin/accounts/${id}/role`, { method: 'PATCH', body: { role } }),
  saveCategory: (body: CategoryInput, id?: number) => request<Category>(
    id === undefined ? '/admin/categories' : `/admin/categories/${id}`,
    { method: id === undefined ? 'POST' : 'PUT', body },
  ),
  deleteCategory: (id: number) => request<void>(`/admin/categories/${id}`, { method: 'DELETE' }),
}
