import type {
  AppStatus, BuildStatus, CheckGroup, CheckStatus, CompatibilityStatus, HostingStatus, IconKey, InstanceColor, InstanceIcon, ManifestProfile,
  Method, PackageStatus, Platform, Role, RuntimeState, Transition,
} from './api/contracts'

export const searchPlaceholder = 'What do you need help with?'

export const platforms: Record<Platform, string> = {
  web: 'Web', ios: 'iPhone & iPad', android: 'Android', macos: 'macOS', windows: 'Windows', linux: 'Linux',
}

export const methods: Record<Method, string> = {
  browser: 'Browser', download: 'Download', source: 'GitHub', self_host: 'Self-host', managed: 'Managed hosting',
}

export const statuses: Record<AppStatus, string> = {
  draft: 'Draft', pending_review: 'In review', published: 'Published', rejected: 'Rejected', archived: 'Archived',
}

export const transitions: Record<Transition, string> = {
  submit: 'Submit for review', withdraw: 'Withdraw submission', publish: 'Approve and publish', reject: 'Reject',
  archive: 'Archive', restore: 'Restore draft',
}

export const roleLabels: Record<Role, string> = { user: 'Viber', admin: 'Admin' }

export const navigation = {
  home: 'Home', explore: 'Explore', myApps: 'My Apps', saved: 'Saved', studio: 'Studio', account: 'Account',
  signIn: 'Sign in', signUp: 'Sign up', openAdmin: 'Open Admin Console', switchView: 'Switch to Viber View',
}

export const studioImport = 'Import application'

export const packageReview = {
  title: 'Package review', listing: 'Listing review', track: 'Track this commit', refresh: 'Refresh build',
  installPrivately: 'Install privately', commit: 'Source commit', manifest: 'Pinned manifest',
  architecture: 'Architecture', image: 'Local image ID', stageHelp: 'Mac terminal commands',
  prepareBuild: 'Prepare for browser review', openConsole: 'Review packages in Admin Console',
  reviewPrepared: 'Review prepared build', approveForListing: 'Approve for this listing',
}

export const packageStatuses: Record<PackageStatus, string> = {
  untracked: 'No tracked build', awaiting_image: 'Awaiting local image',
  awaiting_approval: 'Awaiting package approval', approved: 'Approved locally',
}

export const hostingStatuses: Record<HostingStatus, string> = {
  unchecked: 'Compatibility unchecked', source_only: 'Source only', manifest_missing: 'Manifest missing',
  issues: 'Compatibility issues', check_unavailable: 'Compatibility check unavailable',
  package_review: 'Ready for package review', awaiting_approval: 'Awaiting package review', approved: 'Approved',
  installable: 'Installable', unavailable: 'Temporarily unavailable',
}

export const buildStatuses: Record<BuildStatus, string> = {
  waiting: 'Waiting for GitHub Actions', queued: 'Build queued', running: 'Building', failed: 'Build did not succeed',
  artifact_missing: 'Downloadable artifact unavailable', artifact_ready: 'Artifact ready to download',
}

export const manifestProfiles: Record<ManifestProfile, string> = {
  local: 'Local runtime', 'inventory-v03': 'Reviewed Inventory 1.2.0',
}

export const compatibilityStatuses: Record<CompatibilityStatus, string> = {
  ready_for_review: 'Manifest ready for review', needs_attention: 'Changes needed',
  missing: 'Manifest missing', unavailable: 'Manifest unavailable',
}

export const checkStatuses: Record<CheckStatus, string> = {
  passed: 'Passed', needs_attention: 'Needs attention', missing: 'Missing', unverified: 'Not verified', unsupported: 'Unsupported',
}

export const compatibilityGroups: Record<CheckGroup, string> = {
  application: 'Application information', build: 'Build readiness', runtime: 'Runtime compatibility', verification: 'Verification',
}

export const compatibilityCopy = {
  report: 'Compatibility report',
  prompt: 'Creator integration prompt',
  copyPrompt: 'Copy integration prompt',
  sharing: 'Share through a reviewed listing with a source, download, website, or self-hosting link.',
  staticChecks: 'Source and manifest checks are static. See Verification for the evidence available for this build.',
}

export const categoryIcons: Record<IconKey, string> = {
  home: 'Home', wallet: 'Wallet', checklist: 'Checklist', heart: 'Heart',
  book: 'Book', palette: 'Palette', tools: 'Tools',
}
export const connectionIcons: Record<InstanceIcon, string> = {
  initials: 'Initials', catalog: 'Catalog icon', box: 'Box', heart: 'Heart',
  wallet: 'Wallet', photos: 'Photos', video: 'Video', tools: 'Tools',
}

export const connectionColors: Record<InstanceColor, string> = {
  indigo: 'Indigo', blue: 'Blue', mint: 'Mint', rose: 'Rose', amber: 'Amber', slate: 'Slate',
}

export const runtimeStates: Record<RuntimeState, string> = {
  installing: 'Installing', starting: 'Starting', checking_readiness: 'Checking readiness', running: 'Running', stopped: 'Stopped',
  unhealthy: 'Unhealthy', error: 'Needs attention', unavailable: 'Runtime unavailable',
  removing: 'Removing', removed: 'Removed',
}

export const localInstallations = {
  title: 'Available packages',
  install: 'Install',
  installAnother: 'Install another copy',
  refresh: 'Refresh status',
  noLogin: 'This app has no sign-in. Other users or processes on this Mac may be able to open it.',
}
