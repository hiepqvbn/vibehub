import { Archive, ListChecks, LogOut, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { AppStatus } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { statuses } from '../../copy'
import { dateLabel, usePageTitle, useResource } from '../../utils/resources'
import { AppIcon } from '../catalog/AppCard'
import { useAuth } from './AuthContext'

export function StaffGate({ admin = false }: { admin?: boolean }) {
  const auth = useAuth()
  const location = useLocation()
  if (auth.loading) return <div className="container page"><Loading label="Checking sign-in…" /></div>
  if (auth.error) return <div className="container page"><ErrorState error={auth.error} retry={auth.retry} /></div>
  if (!auth.account) return <Navigate to="/sign-in" state={{ returnTo: location.pathname }} replace />
  if (auth.account.role === 'user') return <Navigate to="/my-apps" replace />
  if (admin && auth.account.role !== 'admin') return <Navigate to="/creator" replace />
  if (!admin && auth.account.role === 'admin') return <Navigate to="/admin" replace />
  return <Outlet />
}

export function StaffLayout({ admin = false }: { admin?: boolean }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<unknown>()
  const [leaving, setLeaving] = useState(false)
  async function signOut() {
    setLeaving(true)
    setError(undefined)
    try {
      await auth.signOut()
      navigate('/', { replace: true })
    } catch (failure) {
      setError(failure)
    } finally {
      setLeaving(false)
    }
  }

  return (
    <div className="container page staff-page">
      <div className="staff-toolbar">
        <nav className="staff-nav" aria-label={admin ? 'Admin dashboard' : 'Creator dashboard'}>
          {admin ? <>
            <NavLink end to="/admin">Applications</NavLink>
            <NavLink to="/admin/review">Review queue</NavLink>
            <NavLink to="/admin/categories">Categories</NavLink>
            <NavLink to="/admin/creators">Account access</NavLink>
          </> : <NavLink to="/creator">My applications</NavLink>}
        </nav>
        <div className="staff-session">
          <span>{auth.account?.display_name}</span>
          <button className="button secondary compact" disabled={leaving} onClick={signOut}>
            <LogOut size={15} aria-hidden="true" /> Sign out
          </button>
        </div>
      </div>
      <Notice error={error} />
      <Outlet />
    </div>
  )
}

export function StatusBadge({ status }: { status: AppStatus }) {
  return <span className={`status-badge status-${status}`}>{statuses[status]}</span>
}

export function Dashboard({ admin = false, review = false }: { admin?: boolean; review?: boolean }) {
  const title = review ? 'Review queue' : admin ? 'Manage applications' : 'My applications'
  usePageTitle(title)
  const index = admin ? '/admin' : '/creator'
  const apps = useResource(api.managedApps)
  const [filter, setFilter] = useState('all')
  const filtered = (apps.data ?? []).filter(app => review
    ? app.status === 'pending_review'
    : filter === 'all' || app.status === filter)
  return (
    <>
      <PageIntro
        title={title}
        description={review ? 'Review listings that creators have submitted.' : 'Save drafts, preview listings, and manage what appears in the catalog.'}
      >
        {!review && <Link className="button primary" to={`${index}/apps/new`}><Plus size={18} aria-hidden="true" /> Add application</Link>}
      </PageIntro>
      {!review && (
        <label className="field staff-filter"><span>Status</span>
          <select value={filter} onChange={event => setFilter(event.target.value)}>
            <option value="all">All statuses</option>
            {Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      )}
      {apps.loading && <Loading label="Loading listings…" />}
      {apps.error && <ErrorState error={apps.error} retry={apps.retry} />}
      {apps.data && (filtered.length ? (
        <ul className="listing-list">
          {filtered.map(app => (
            <li className="listing-row" key={app.id}>
              <AppIcon app={app} />
              <div className="listing-label">
                <Link to={`${index}/apps/${app.id}`}>{app.name}</Link>
                <p>{admin ? `${app.creator} · ` : ''}{app.category.name} <span>· {dateLabel.format(new Date(app.updated_at))}</span></p>
              </div>
              <div className="listing-state"><StatusBadge status={app.status} />{app.is_featured && <span className="tag">Featured</span>}</div>
              <div className="listing-actions">
                <Link className="button secondary compact" to={`${index}/apps/${app.id}/preview`}>Preview</Link>
                <Link className="button secondary compact" to={`${index}/apps/${app.id}`}>{review ? 'Review' : 'Edit'}</Link>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          icon={review ? ListChecks : Archive}
          title={review ? 'You’re all caught up' : filter === 'all' ? 'Your listings start here' : 'No listings with this status'}
          description={review ? 'New submissions will appear here.' : filter === 'all'
            ? 'Add an application to create your first draft.' : 'Choose another status to see more listings.'}
        />
      ))}
    </>
  )
}
