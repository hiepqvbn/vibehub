import { Archive, FileInput, ListChecks, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet } from 'react-router-dom'
import { api } from '../../api/client'
import type { AppStatus } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, PageIntro } from '../../components/Interface'
import { hostingStatuses, packageReview, statuses, studioImport } from '../../copy'
import { dateLabel, usePageTitle, useResource } from '../../utils/resources'
import { AppIcon } from '../catalog/AppCard'

export function StudioLayout() {
  return <div className="container page staff-page"><Outlet /></div>
}

export function StatusBadge({ status, withLabel = false }: { status: AppStatus; withLabel?: boolean }) {
  return <span className={`status-badge status-${status}`}>{withLabel && `${packageReview.listing} · `}{statuses[status]}</span>
}

export function Dashboard({ admin = false, review = false }: { admin?: boolean; review?: boolean }) {
  const title = review ? 'Review queue' : admin ? 'Applications' : 'VibeHub Studio'
  usePageTitle(title)
  const index = admin ? '/admin' : '/studio'
  const apps = useResource(admin ? api.moderateApps : api.managedApps)
  const [filter, setFilter] = useState('all')
  const filtered = (apps.data ?? []).filter(app => review
    ? app.status === 'pending_review'
    : filter === 'all' || app.status === filter)
  return (
    <>
      <PageIntro title={title}
        description={review ? 'Review listings submitted by Vibers.' : admin ? 'Manage catalog listings and submissions.' : undefined}>
        {!admin && <div className="button-row">
          <Link className="button secondary" to="/studio/import"><FileInput size={17} aria-hidden="true" />{studioImport}</Link>
          <Link className="button primary" to="/studio/apps/new"><Plus size={18} aria-hidden="true" /> Create application</Link>
        </div>}
      </PageIntro>
      {!review && (
        <div className="workspace-list-controls">
          {!admin && <h2>My applications</h2>}
          <label className="field staff-filter"><span>Status</span>
            <select value={filter} onChange={event => setFilter(event.target.value)}>
              <option value="all">All statuses</option>
              {Object.entries(statuses).filter(([value]) => !admin || value !== 'draft')
                .map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
        </div>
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
                <p>{[admin ? app.creator : '', app.category?.name, dateLabel.format(new Date(app.updated_at))].filter(Boolean).join(' · ')}</p>
              </div>
              <div className="listing-state">
                <StatusBadge status={app.status} withLabel />
                {app.hosting_status !== 'unchecked' && <span className="connection-hint">{hostingStatuses[app.hosting_status]}</span>}
                {app.is_featured && <span className="tag">Featured</span>}
              </div>
              <div className="listing-actions">
                {!admin && <Link className="button secondary compact" to={`${index}/apps/${app.id}/preview`}>Preview</Link>}
                <Link className="button secondary compact" to={`${index}/apps/${app.id}`}>
                  {admin && app.status === 'pending_review' ? 'Review'
                    : app.status === 'archived' || app.status === 'pending_review' || (admin && app.status === 'rejected') ? 'View' : 'Edit'}
                </Link>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          icon={review ? ListChecks : Archive}
          title={review ? 'No submissions to review' : 'No applications to show'}
          description={review ? 'New submissions will appear here.' : !admin && filter === 'all'
            ? 'Create an application to save your first draft.' : 'Listings will appear when they match this status.'}
        />
      ))}
    </>
  )
}
