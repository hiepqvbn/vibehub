export type Role = 'admin' | 'user'
export type IconKey = 'home' | 'wallet' | 'checklist' | 'heart' | 'book' | 'palette' | 'tools'
export type Platform = 'web' | 'ios' | 'android' | 'macos' | 'windows' | 'linux'
export type Method = 'browser' | 'download' | 'source' | 'self_host' | 'managed'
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
  'installing' | 'starting' | 'checking_readiness' | 'running' | 'stopped' | 'unhealthy' | 'error' | 'unavailable'
  | 'removing' | 'removed'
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
  storage_count: number | null
}

export interface InstallListing {
  id: number
  name: string
  icon_url: string | null
  category: Category | null
}

export interface InstallOptions {
  enabled: boolean
  gui_approval: boolean
  reason: string | null
  availability: RuntimeAvailability | null
  approved_packages: number | null
  application: InstallListing | null
  installable_applications: number[]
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
  application_id?: number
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
  installation_eligible: boolean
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
  installable: boolean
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
  package_status: PackageStatus
  hosting_status: HostingStatus
}

export interface ManagedApp extends ListingData {
  id: number
  status: AppStatus
  visibility: Visibility
  revision: number
  keywords: string[]
  review_note: string
  package_release: PackageRelease | null
  source_repository: RepositorySource | null
  compatibility_report: CompatibilityReport | null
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
export type Architecture = 'arm64' | 'amd64'
export type PackageStatus = 'untracked' | 'awaiting_image' | 'awaiting_approval' | 'approved'
export type HostingStatus = 'unchecked' | 'source_only' | 'manifest_missing' | 'issues' | 'check_unavailable'
  | 'package_review' | 'awaiting_approval' | 'approved' | 'installable' | 'unavailable'
export type BuildStatus = 'waiting' | 'queued' | 'running' | 'failed' | 'artifact_missing' | 'artifact_ready'

export interface SourcePin {
  repository_url: string
  commit: string
  profile: ManifestProfile
}

export interface SourcePreview extends SourcePin {
  manifest_digest: string | null
  build_issue: string | null
}

export interface RepositorySource {
  repository_url: string
  repository_id: number | null
  commit: string | null
  manifest_version: string | null
  release_tag: string | null
}

export interface ImportTarget {
  id: number
  name: string
  status: AppStatus
}

export type ImportField = 'name' | 'short_description' | 'description' | 'version' | 'license' | 'tags'
  | 'repository' | 'download'

export interface ImportSelection {
  preview_id: string
  separate_import?: boolean
}

export interface BuildArtifact {
  id: number
  architecture: Architecture
  digest: string
}

export interface PackageRelease {
  source: SourcePreview
  manifest: {
    spec_version: string
    app: { id: string; version: string }
    package: { architectures: Architecture[] }
    http: { internal_port: number; health_path: string }
    storage: Array<{ path: string }>
  }
  build: { status: BuildStatus; run_id: number | null; artifacts: BuildArtifact[] }
  stage: { run_id: number; artifact: BuildArtifact; image_id: string } | null
  status: PackageStatus
  browser_review_prepared?: boolean
}
export type CompatibilityStatus = 'ready_for_review' | 'needs_attention' | 'missing' | 'unavailable'
export type CheckStatus = 'passed' | 'needs_attention' | 'missing' | 'unverified' | 'unsupported'
export type CheckGroup = 'application' | 'build' | 'runtime' | 'verification'

export interface CompatibilityCheck {
  label: string
  status: CheckStatus
  detail: string
  key?: string | null
  group?: CheckGroup
  why?: string | null
  action?: string | null
  blocks?: 'installation' | 'creator_build' | null
}

export interface ManifestSummary {
  spec_version: string
  application_id: string
  version: string
  artifact: 'image' | 'recipe'
  architectures: Architecture[]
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
  checks: CompatibilityCheck[]
  commit?: string | null
  build_run_id?: number | null
}

export interface ImportPreview {
  draft: AppInput | null
  homepage: string | null
  report: CompatibilityReport
  notices: string[]
  source?: SourcePreview | null
  repository: RepositorySource | null
  preview_id: string
  existing: ImportTarget[]
  linkable: ImportTarget[]
}

export interface PackageConsoleData {
  enabled: boolean
  reason: string | null
  packages: Array<ApprovedPackage & { application: ImportTarget | null; associated: boolean; legacy: boolean }>
  applications: ImportTarget[]
  candidates: PreparedPackage[]
  gui_approval: boolean
}

export interface PreparedPackage {
  id: string
  name: string
  version: string
  architecture: Architecture
  application: ImportTarget | null
  can_install: boolean
}

export interface LocalPackageReview {
  id: string
  profile: ManifestProfile
  architecture: Architecture
  image_id: string
  relay_image_id: string
  manifest_digest: string | null
  review_token: string | null
  user: string | null
  creator_build: {
    application_id: number
    repository_url: string
    commit: string
    run_id: number
    artifact_id: number
    artifact_digest: string
  } | null
  manifest: PackageRelease['manifest'] & {
    app: { name: string; repository?: string | null }
    network: { ingress: string; egress: string }
    authentication: { mode: 'none' | 'standalone' }
    storage: Array<{ path: string; name: string }>
    configuration: Array<{ key: string; required: boolean; secret: boolean }>
  }
}

export interface AppPage {
  items: AppCardData[]
  total: number
  page: number
  size: number
}
