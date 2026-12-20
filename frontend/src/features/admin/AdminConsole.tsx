import {
  ArrowLeft, Boxes, ClipboardList, Gauge, Grid2X2, LayoutDashboard, Settings, Tags, Users,
} from 'lucide-react'
import { useEffect, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { api } from '../../api/client'
import type { RuntimeAvailability } from '../../api/contracts'
import { Brand, EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { navigation } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { useCatalog } from '../catalog/CatalogContext'

const sections = [
  { path: '/admin', label: 'Overview', icon: LayoutDashboard },
  { path: '/admin/vibers', label: 'Vibers', icon: Users },
  { path: '/admin/apps', label: 'Applications', icon: Grid2X2 },
  { path: '/admin/review', label: 'Review queue', icon: ClipboardList },
  { path: '/admin/categories', label: 'Categories', icon: Tags },
  { path: '/admin/packages', label: 'Packages', icon: Boxes },
  { path: '/admin/infrastructure', label: 'Infrastructure', icon: Gauge },
  { path: '/admin/settings', label: 'Settings', icon: Settings },
]

export function AdminLayout() {
  const { pathname } = useLocation()
  const catalog = useCatalog()

  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="admin-console">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="admin-header">
        <div className="container admin-header-inner">
          <div className="admin-identity"><Brand /><span>Admin Console</span></div>
          <Link className="button secondary" to="/"><ArrowLeft size={16} aria-hidden="true" />{navigation.switchView}</Link>
        </div>
      </header>
      {catalog.data?.demo && <div className="demo-bar">Demo catalog · Fictional listings for local development</div>}
      <div className="container admin-layout">
        <aside className="admin-sidebar">
          <nav aria-label="Admin sections">
            {sections.map(({ path, label, icon: Icon }) => (
              <NavLink to={path} end={path === '/admin'} key={path}><Icon size={17} aria-hidden="true" />{label}</NavLink>
            ))}
          </nav>
        </aside>
        <main id="main-content" className="admin-content" tabIndex={-1}><Outlet /></main>
      </div>
    </div>
  )
}

function Facts({ items, className = '' }: { items: Array<[string, ReactNode]>; className?: string }) {
  return <dl className={`admin-facts ${className}`}>{items.map(([label, value]) => (
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
  ))}</dl>
}

function runtimeLabel(runtime: RuntimeAvailability | null) {
  if (!runtime) return 'Unavailable to this account'
  return runtime.available ? 'Available' : 'Unavailable'
}

export function Overview() {
  usePageTitle('Admin overview')
  const result = useResource(api.overview)
  const data = result.data
  return (
    <>
      <PageIntro title="Overview" description="Accounts, catalog activity, and local hosting." />
      {result.loading && <Loading label="Loading overview…" />}
      {result.error && <ErrorState error={result.error} retry={result.retry} />}
      {data && <>
        <Facts className="overview-metrics" items={[
          ['Registered accounts', <Link to="/admin/vibers">{data.accounts}</Link>],
          ['Published applications', <Link to="/admin/apps">{data.published_apps}</Link>],
          ['Pending submissions', <Link to="/admin/review">{data.pending_submissions}</Link>],
          ['Approved packages', data.approved_packages ?? 'Unavailable'],
          ['Managed installations', data.managed_instances],
          ['Local runtime', runtimeLabel(data.runtime)],
        ]} />
        {data.runtime_reason && <p className="connection-hint">{data.runtime_reason}</p>}
      </>}
    </>
  )
}

export function PackagesAdmin() {
  usePageTitle('Packages')
  const result = useResource(api.adminPackages)
  const data = result.data
  return (
    <>
      <PageIntro title="Packages" description="Local image approvals are managed in the Mac terminal." />
      {result.loading && <Loading label="Checking local packages…" />}
      {result.error && <ErrorState error={result.error} retry={result.retry} />}
      {data?.reason && <Notice>{data.reason}</Notice>}
      {data?.packages.length ? <ul className="listing-list">
        {data.packages.map(pkg => (
          <li className="admin-row" key={pkg.id}>
            <div className="listing-label">
              <strong>{pkg.name}</strong>
              <p>Version {pkg.version} · {pkg.app_id}</p>
              {pkg.catalog_slug && <p>Linked listing · {pkg.catalog_slug}</p>}
              {pkg.reason && <p>{pkg.reason}</p>}
            </div>
            <span className={`status-badge ${pkg.available ? 'status-published' : 'status-archived'}`}>
              {pkg.available ? 'Ready to install' : 'Unavailable'}
            </span>
          </li>
        ))}
      </ul> : data?.approved_packages === 0 && <EmptyState title="No approved packages"
        description="The local agent will list reviewed images after you approve them in the terminal." />}
    </>
  )
}

export function InfrastructureAdmin() {
  usePageTitle('Infrastructure')
  const result = useResource(api.infrastructure)
  const data = result.data
  return (
    <>
      <PageIntro title="Infrastructure" description="Observe the local runtime and catalog installation count.">
        <button className="button secondary" type="button" onClick={result.retry} disabled={result.loading}>Refresh status</button>
      </PageIntro>
      {result.loading && <Loading label="Checking runtime…" />}
      {result.error && <ErrorState error={result.error} retry={result.retry} />}
      {data && <>
        <Facts items={[
          ['Local runtime', runtimeLabel(data.runtime)],
          ['Docker architecture', data.runtime?.architecture ?? 'Unavailable'],
          ['Managed installations', data.managed_instances],
        ]} />
        {data.runtime_reason && <Notice>{data.runtime_reason}</Notice>}
        {data.runtime?.available && <p className="connection-hint">See CPU, memory, and uptime in the Advanced information for your installations. <Link
          className="text-link" to="/my-apps">Open My Apps</Link></p>}
      </>}
    </>
  )
}

export function SettingsAdmin() {
  usePageTitle('Settings')
  const result = useResource(api.adminSettings)
  const data = result.data
  return (
    <>
      <PageIntro title="Settings" description="Change local configuration in the VibeHub .env file and restart the catalog." />
      {result.loading && <Loading label="Loading settings…" />}
      {result.error && <ErrorState error={result.error} retry={result.retry} />}
      {data && <Facts items={[
        ['Catalog profile', data.profile === 'demo' ? 'Demo' : 'Local'],
        ['Self-registration', data.registration_enabled ? 'Enabled' : 'Disabled'],
        ['Minimum password length', data.minimum_length],
        ['Session duration', data.session_hours + ' hours'],
        ['Catalog access', data.lan_enabled ? 'Private LAN' : 'Loopback only'],
      ]} />}
    </>
  )
}
