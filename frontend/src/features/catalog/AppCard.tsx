import {
  Bookmark, BookOpen, ClipboardCheck, CodeXml, Download, Globe, HeartPulse, House,
  Palette, Server, Wallet, Wrench, type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { AppCardData, IconKey, ListingCardData, Method } from '../../api/contracts'
import { methods } from '../../copy'
import { errorText } from '../../utils/resources'
import { useAuth } from '../auth/AuthContext'
import { useSaved } from '../favorites/SavedContext'

const categoryGlyphs: Record<IconKey, LucideIcon> = {
  home: House, wallet: Wallet, checklist: ClipboardCheck, heart: HeartPulse,
  book: BookOpen, palette: Palette, tools: Wrench,
}

export const methodIcons: Record<Method, LucideIcon> = {
  browser: Globe, download: Download, source: CodeXml, self_host: Server, managed: Download,
}

export function CategoryGlyph({ icon, size = 20 }: { icon: IconKey; size?: number }) {
  const Glyph = categoryGlyphs[icon]
  return <Glyph size={size} strokeWidth={1.9} aria-hidden="true" />
}

export function AppIcon({ app, large = false }: { app: Pick<ListingCardData, 'category' | 'icon_url'>; large?: boolean }) {
  const [broken, setBroken] = useState<string>()
  const icon = app.category?.icon ?? 'tools'
  return (
    <span className={`app-icon theme-${icon} ${large ? 'app-icon-large' : ''}`} aria-hidden="true">
      {app.icon_url && app.icon_url !== broken ? (
        <img
          src={app.icon_url} alt="" loading={large ? 'eager' : 'lazy'} referrerPolicy="no-referrer"
          onError={() => setBroken(app.icon_url ?? undefined)}
        />
      ) : <CategoryGlyph icon={icon} size={large ? 39 : 25} />}
    </span>
  )
}

export function SaveButton({ app, withText = false }: { app: Pick<AppCardData, 'slug' | 'name'>; withText?: boolean }) {
  const auth = useAuth()
  const saved = useSaved()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const selected = saved.apps.some(item => item.slug === app.slug)
  const buttonClass = `save-button ${selected ? 'is-saved' : ''} ${withText ? 'button secondary' : ''}`

  async function toggle() {
    setBusy(true)
    setError(undefined)
    try {
      await saved.setSaved(app.slug, !selected)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  if (auth.loading) return null
  if (!auth.account) return (
    <Link to="/sign-in" className={buttonClass} aria-label={`Sign in to save ${app.name}`} title="Sign in to save"
      state={{ returnTo: `/apps/${app.slug}`, prompt: `Sign in to save ${app.name}.` }}>
      <Bookmark size={18} aria-hidden="true" />{withText && 'Save'}
    </Link>
  )
  return (
    <div className="save-control">
      <button type="button" className={buttonClass} aria-pressed={selected}
        aria-label={selected ? `Remove ${app.name} from saved apps` : `Save ${app.name}`}
        title={selected ? 'Remove bookmark' : 'Save app'} disabled={busy || saved.loading}
        onClick={() => void toggle()}>
        <Bookmark size={18} fill={selected ? 'currentColor' : 'none'} aria-hidden="true" />
        {withText && (selected ? 'Saved' : 'Save')}
      </button>
      {Boolean(error) && <small className="save-error" role="alert">{errorText(error)}</small>}
    </div>
  )
}

export function AppCard({ app }: { app: AppCardData }) {
  return (
    <article className="app-card">
      <div className="app-card-top">
        <AppIcon app={app} />
        <div className="app-card-heading">
          <p className="app-category">{app.category.name}</p>
          <h3><Link to={`/apps/${app.slug}`}>{app.name}</Link></h3>
        </div>
        <SaveButton app={app} />
      </div>
      <p className="app-card-description">{app.short_description}</p>
      <div className="app-card-meta">
        {app.methods.length ? app.methods.map(method => {
          const Icon = methodIcons[method]
          return <span className="method-pill" key={method}><Icon size={13} aria-hidden="true" />
            {method === 'managed' && app.installable ? 'Installable' : methods[method]}</span>
        }) : app.tags.slice(0, 2).map(tag => <span className="tag" key={tag}>{tag}</span>)}
      </div>
    </article>
  )
}

export function AppGrid({ apps }: { apps: AppCardData[] }) {
  return <div className="app-grid">{apps.map(app => <AppCard key={app.slug} app={app} />)}</div>
}
