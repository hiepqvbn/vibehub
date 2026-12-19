import {
  Bookmark, BookOpen, ClipboardCheck, Download, Globe, HeartPulse, House,
  Palette, Server, Wallet, Wrench, type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { AppCardData, IconKey, Method } from '../../api/contracts'
import { methods } from '../../copy'
import { useSaved } from '../favorites/SavedContext'

const categoryGlyphs: Record<IconKey, LucideIcon> = {
  home: House, wallet: Wallet, checklist: ClipboardCheck, heart: HeartPulse,
  book: BookOpen, palette: Palette, tools: Wrench,
}

export const methodIcons: Record<Method, LucideIcon> = {
  browser: Globe, download: Download, self_host: Server,
}

export function CategoryGlyph({ icon, size = 20 }: { icon: IconKey; size?: number }) {
  const Glyph = categoryGlyphs[icon]
  return <Glyph size={size} strokeWidth={1.9} aria-hidden="true" />
}

export function AppIcon({ app, large = false }: { app: AppCardData; large?: boolean }) {
  const [broken, setBroken] = useState<string>()
  return (
    <span className={`app-icon theme-${app.category.icon} ${large ? 'app-icon-large' : ''}`} aria-hidden="true">
      {app.icon_url && app.icon_url !== broken ? (
        <img
          src={app.icon_url} alt="" loading={large ? 'eager' : 'lazy'} referrerPolicy="no-referrer"
          onError={() => setBroken(app.icon_url ?? undefined)}
        />
      ) : <CategoryGlyph icon={app.category.icon} size={large ? 39 : 25} />}
    </span>
  )
}

export function SaveButton({ app, withText = false }: { app: AppCardData; withText?: boolean }) {
  const { saved, toggle } = useSaved()
  const selected = saved.includes(app.slug)
  return (
    <button
      type="button" className={`save-button ${selected ? 'is-saved' : ''} ${withText ? 'button secondary' : ''}`}
      aria-pressed={selected}
      aria-label={selected ? `Remove ${app.name} from saved apps` : `Save ${app.name}`}
      title={selected ? 'Remove bookmark' : 'Bookmark'}
      onClick={() => toggle(app.slug)}
    >
      <Bookmark size={18} fill={selected ? 'currentColor' : 'none'} aria-hidden="true" />
      {withText && (selected ? 'Saved' : 'Bookmark')}
    </button>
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
          return <span className="method-pill" key={method}><Icon size={13} aria-hidden="true" />{methods[method]}</span>
        }) : app.tags.slice(0, 2).map(tag => <span className="tag" key={tag}>{tag}</span>)}
      </div>
    </article>
  )
}

export function AppGrid({ apps }: { apps: AppCardData[] }) {
  return <div className="app-grid">{apps.map(app => <AppCard key={app.slug} app={app} />)}</div>
}
