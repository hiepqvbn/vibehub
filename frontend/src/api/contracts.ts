export type Role = 'admin' | 'user'
export type IconKey = 'home' | 'wallet' | 'checklist' | 'heart' | 'book' | 'palette' | 'tools'
export type Platform = 'web' | 'ios' | 'android' | 'macos' | 'windows' | 'linux'
export type Method = 'browser' | 'download' | 'self_host'
export type Sort = 'recent' | 'name'
export type AppStatus = 'draft' | 'pending_review' | 'published' | 'rejected' | 'archived'
export type StudioAction = 'submit' | 'withdraw' | 'archive' | 'restore'
export type ModerationAction = 'publish' | 'reject' | 'archive'
export type Transition = StudioAction | ModerationAction
export type Visibility = 'private' | 'catalog'
export type LinkType = 'live' | 'download' | 'repository' | 'documentation' | 'self_host'

export interface Account {
  id: number
  username: string
  display_name: string
  role: Role
  is_active: boolean
}

export interface AccountInput {
  username: string
  display_name: string
  password: string
}

export interface SessionAccount extends Account {
  start_in_my_apps: boolean
}

export interface RegistrationPolicy {
  enabled: boolean
  minimum_length: number
}

export interface AdminSettings {
  profile: 'local' | 'demo'
  registration_enabled: boolean
  minimum_length: number
  session_hours: number
  lan_enabled: boolean
}

export type InstanceIcon = 'initials' | 'catalog' | 'box' | 'heart' | 'wallet' | 'photos' | 'video' | 'tools'
export type InstanceColor = 'indigo' | 'blue' | 'mint' | 'rose' | 'amber' | 'slate'
export type RuntimeState =
  'installing' | 'starting' | 'running' | 'stopped' | 'unhealthy' | 'error' | 'unavailable' | 'removing' | 'removed'
export type LifecycleAction = 'start' | 'stop' | 'restart' | 'recreate'

export interface InstanceRuntime {
  state: RuntimeState
  desired_state: 'running' | 'stopped' | 'removed'
  health: boolean | null
  state_changed_at: string | null
  error: string | null
}

export interface ApprovedPackage {
  id: string
  app_id: string
  name: string
  version: string
  catalog_slug: string | null
  authentication: 'none' | 'standalone'
  available: boolean
  reason: string | null
}

export interface InstallOptions {
  enabled: boolean
  reason: string | null
  availability: RuntimeAvailability | null
  approved_packages: number | null
  packages: ApprovedPackage[]
  instances: InstanceCardData[]
}

export type InstallTarget = { slug: string; listingId?: never } | { listingId: number; slug?: never }

export interface RuntimeAvailability {
  available: boolean
  reason: string | null
  architecture: string | null
}

export interface Infrastructure {
  managed_instances: number
  runtime: RuntimeAvailability | null
  runtime_reason: string | null
}

export interface AdminOverview extends Infrastructure {
  accounts: number
  published_apps: number
  pending_submissions: number
  approved_packages: number | null
}

export interface InstallInput {
  package_id: string
  install_key: string
  display_name: string | null
}

export interface RuntimeUsage {
  cpu_percent: number | null
  memory_bytes: number | null
  uptime_seconds: number | null
}

export interface InstanceInput {
  display_name: string
  launch_url: string
  description: string | null
  location_label: string | null
  installed_version: string | null
  application_slug: string | null
  icon: InstanceIcon
  color: InstanceColor
}

export interface InstanceCardData {
  id: number
  display_name: string
  application_name: string | null
  description: string | null
  location_label: string | null
  icon: InstanceIcon
  color: InstanceColor
  runtime_type: 'external' | 'managed_container'
  installed_version: string | null
  managed: InstanceRuntime | null
  is_pinned: boolean
  catalog_icon_url: string | null
  catalog_icon: IconKey | null
  last_opened_at: string | null
  created_at: string
}

export interface InstanceDetail extends InstanceCardData {
  launch_url: string | null
  application_slug: string | null
  updated_at: string
}

export interface CategoryInput {
  name: string
  description: string
  icon: IconKey
  position: number
}

export interface Category extends CategoryInput {
  id: number
  slug: string
}

export interface Catalog {
  categories: Category[]
  tags: string[]
  demo: boolean
}

export interface Screenshot {
  url: string
  alt: string
}

export interface ListingCardData {
  slug: string
  name: string
  short_description: string
  creator: string
  category: Category | null
  icon_url: string | null
  tags: string[]
  platforms: Platform[]
  methods: Method[]
  is_featured: boolean
  published_at: string | null
  updated_at: string
}

export interface AppCardData extends ListingCardData {
  category: Category
}

export interface ListingData extends ListingCardData {
  description: string
  problem_statement: string
  features: string[]
  screenshots: Screenshot[]
  links: Partial<Record<LinkType, string | null>>
  version: string
  license: string
  privacy_information: string
  installation_guide: string
}

export interface AppDetailData extends ListingData {
  category: Category
  related: AppCardData[]
}

export interface ManagedCardData extends ListingCardData {
  id: number
  status: AppStatus
  visibility: Visibility
}

export interface ManagedApp extends ListingData {
  id: number
  status: AppStatus
  visibility: Visibility
  revision: number
  keywords: string[]
  review_note: string
}

export interface AppInput {
  name: string
  short_description: string
  category_id: number | null
  description: string
  problem_statement: string
  icon_url: string | null
  version: string
  license: string
  privacy_information: string
  installation_guide: string
  tags: string[]
  features: string[]
  screenshots: Screenshot[]
  links: Partial<Record<LinkType, string | null>>
  platforms: Platform[]
  keywords: string[]
}

export type ManifestProfile = 'local' | 'inventory-v03'
export type CompatibilityStatus = 'ready_for_review' | 'needs_attention' | 'missing' | 'unavailable'
export type CheckStatus = 'passed' | 'needs_attention' | 'unverified'

export interface ManifestSummary {
  spec_version: string
  application_id: string
  version: string
  artifact: 'image' | 'recipe'
  architectures: Array<'arm64' | 'amd64'>
  internal_port: number
  health_path: string
  storage_paths: string[]
  ingress: 'loopback' | 'instance_gateway'
  egress: 'deny' | 'allow'
  declared_authentication: 'none' | 'standalone'
  runtime_authentication: 'none' | 'standalone' | null
}

export interface CompatibilityReport {
  profile: ManifestProfile
  status: CompatibilityStatus
  manifest: ManifestSummary | null
  checks: Array<{ label: string; status: CheckStatus; detail: string }>
}

export interface ImportPreview {
  draft: AppInput | null
  homepage: string | null
  report: CompatibilityReport
  notices: string[]
}

export interface AppPage {
  items: AppCardData[]
  total: number
  page: number
  size: number
}
