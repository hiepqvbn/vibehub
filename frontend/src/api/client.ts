import type {
  Account, AccountInput, AppDetailData, AppInput, AppPage, Catalog, Category,
  CategoryInput, InstallInput, InstallOptions, InstanceCardData, InstanceDetail, InstanceInput,
  InvitedRole, LifecycleAction, ManagedApp, ManagedCardData, RuntimeUsage, SessionAccount, Transition,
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
  login: (username: string, password: string) => request<SessionAccount>('/auth/login', {
    method: 'POST', body: { username, password },
  }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  preferences: (start_in_my_apps: boolean) => request<SessionAccount>('/auth/me', {
    method: 'PATCH', body: { start_in_my_apps },
  }),
  myApps: (signal?: AbortSignal) => request<InstanceCardData[]>('/me/apps', { signal }),
  installOptions: (signal?: AbortSignal) => request<InstallOptions>('/me/apps/packages', { signal }),
  install: (body: InstallInput) => request<InstanceDetail>('/me/apps/install', { method: 'POST', body }),
  lifecycle: (id: number, action: LifecycleAction) =>
    request<InstanceDetail>(`/me/apps/${id}/runtime/${action}`, { method: 'POST' }),
  runtimeUsage: (id: number) => request<RuntimeUsage>(`/me/apps/${id}/usage`),
  myApp: (id: string, signal?: AbortSignal) => request<InstanceDetail>(`/me/apps/${encodeURIComponent(id)}`, { signal }),
  connectApp: (body: InstanceInput) => request<InstanceDetail>('/me/apps', { method: 'POST', body }),
  updateConnection: (id: number, body: InstanceInput) => request<InstanceDetail>(`/me/apps/${id}`, { method: 'PUT', body }),
  removeConnection: (id: number) => request<void>(`/me/apps/${id}`, { method: 'DELETE' }),
  pinConnection: (id: number, is_pinned: boolean) => request<InstanceCardData>(`/me/apps/${id}/pin`, {
    method: 'POST', body: { is_pinned },
  }),
  openConnection: (id: number) => request<{ url: string }>(`/me/apps/${id}/open`, { method: 'POST' }),
  managedApps: (signal?: AbortSignal) => request<ManagedCardData[]>('/manage/apps', { signal }),
  managedApp: (id: string, signal?: AbortSignal) => request<ManagedApp>(`/manage/apps/${encodeURIComponent(id)}`, { signal }),
  createApp: (body: AppInput) => request<ManagedApp>('/manage/apps', { method: 'POST', body }),
  saveApp: (id: number, body: AppInput & { revision: number }) =>
    request<ManagedApp>(`/manage/apps/${id}`, { method: 'PUT', body }),
  transition: (id: number, revision: number, action: Transition, note = '') =>
    request<ManagedApp>(`/manage/apps/${id}/transition`, { method: 'POST', body: { revision, action, note } }),
  feature: (id: number, revision: number, is_featured: boolean) =>
    request<ManagedApp>(`/manage/apps/${id}/featured`, { method: 'PATCH', body: { revision, is_featured } }),
  accounts: (signal?: AbortSignal) => request<Account[]>('/admin/accounts', { signal }),
  accountPolicy: (signal?: AbortSignal) => request<{ minimum_length: number }>('/admin/account-policy', { signal }),
  inviteAccount: (body: AccountInput & { role: InvitedRole }) => request<Account>('/admin/accounts', { method: 'POST', body }),
  setAccess: (id: number, is_active: boolean) =>
    request<Account>(`/admin/accounts/${id}`, { method: 'PATCH', body: { is_active } }),
  saveCategory: (body: CategoryInput, id?: number) => request<Category>(
    id === undefined ? '/admin/categories' : `/admin/categories/${id}`,
    { method: id === undefined ? 'POST' : 'PUT', body },
  ),
  deleteCategory: (id: number) => request<void>(`/admin/categories/${id}`, { method: 'DELETE' }),
}
