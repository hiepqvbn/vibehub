export type Role = 'admin' | 'creator'
export type IconKey = 'home' | 'wallet' | 'checklist' | 'heart' | 'book' | 'palette' | 'tools'
export type Platform = 'web' | 'ios' | 'android' | 'macos' | 'windows' | 'linux'
export type Method = 'browser' | 'download' | 'self_host'
export type Sort = 'recent' | 'name'
export type AppStatus = 'draft' | 'pending_review' | 'published' | 'rejected' | 'archived'
export type Transition = 'submit' | 'publish' | 'reject' | 'archive' | 'restore'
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

export interface AppCardData {
  slug: string
  name: string
  short_description: string
  creator: string
  category: Category
  icon_url: string | null
  tags: string[]
  platforms: Platform[]
  methods: Method[]
  is_featured: boolean
  published_at: string | null
  updated_at: string
}

export interface AppDetailData extends AppCardData {
  description: string
  problem_statement: string
  features: string[]
  screenshots: Screenshot[]
  links: Partial<Record<LinkType, string | null>>
  version: string
  license: string
  privacy_information: string
  installation_guide: string
  related: AppCardData[]
}

export interface ManagedCardData extends AppCardData {
  id: number
  status: AppStatus
}

export interface ManagedApp extends AppDetailData {
  id: number
  status: AppStatus
  revision: number
  keywords: string[]
  review_note: string
}

export interface AppInput {
  name: string
  short_description: string
  category_id: number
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

export interface AppPage {
  items: AppCardData[]
  total: number
  page: number
  size: number
}
