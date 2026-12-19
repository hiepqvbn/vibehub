import type { AppStatus, IconKey, Method, Platform, Transition } from './api/contracts'

export const searchPlaceholder = 'What do you need help with?'

export const platforms: Record<Platform, string> = {
  web: 'Web', ios: 'iPhone & iPad', android: 'Android', macos: 'macOS', windows: 'Windows', linux: 'Linux',
}

export const methods: Record<Method, string> = {
  browser: 'Browser', download: 'Download', self_host: 'Self-host',
}

export const statuses: Record<AppStatus, string> = {
  draft: 'Draft', pending_review: 'In review', published: 'Published', rejected: 'Rejected', archived: 'Archived',
}

export const transitions: Record<Transition, string> = {
  submit: 'Submit for review', publish: 'Publish', reject: 'Reject', archive: 'Archive', restore: 'Restore draft',
}

export const categoryIcons: Record<IconKey, string> = {
  home: 'Home', wallet: 'Wallet', checklist: 'Checklist', heart: 'Heart',
  book: 'Book', palette: 'Palette', tools: 'Tools',
}
