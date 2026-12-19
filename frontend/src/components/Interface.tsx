import { ArrowLeft, Compass, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { errorText } from '../utils/resources'

export function Brand({ small = false }: { small?: boolean }) {
  return (
    <Link className={`brand ${small ? 'brand-small' : ''}`} to="/" aria-label="VibeHub home">
      <img src="/brand.svg" width="36" height="36" alt="" />
      <span>VibeHub</span>
    </Link>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <div className="loading" role="status"><span className="spinner" />{label}</div>
}

export function Notice({ error, children }: { error?: unknown; children?: ReactNode }) {
  if (!error && !children) return null
  return (
    <div className={`notice ${error ? 'notice-error' : ''}`} role={error ? 'alert' : 'status'}>
      {error ? errorText(error) : children}
    </div>
  )
}

export function ErrorState({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <EmptyState title="Something went wrong" description={errorText(error)}>
      <button className="button secondary" onClick={retry}>Try again</button>
    </EmptyState>
  )
}

export function EmptyState({ title, description, icon: Icon = Compass, children }: {
  title: string; description: string; icon?: LucideIcon; children?: ReactNode
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon size={24} aria-hidden="true" /></div>
      <div>
        <h2>{title}</h2>
        <p>{description}</p>
        {children && <div className="empty-actions">{children}</div>}
      </div>
    </div>
  )
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link className="back-link" to={to}><ArrowLeft size={16} aria-hidden="true" />{children}</Link>
}

export function PageIntro({ title, description, children }: { title: string; description?: string; children?: ReactNode }) {
  return (
    <div className="page-intro">
      <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
      {children}
    </div>
  )
}
