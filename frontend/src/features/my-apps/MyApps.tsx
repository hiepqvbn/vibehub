import { ArrowUpRight, LayoutGrid, MapPin, MoreHorizontal, Pin, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { InstanceCardData } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { usePageTitle, useResource } from '../../utils/resources'
import { ConnectionIcon } from './ConnectionIcon'

type SortOrder = 'opened' | 'name' | 'added'
const byName = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true })

function ordered(apps: InstanceCardData[], sort: SortOrder) {
  return [...apps].sort((a, b) => {
    if (sort === 'name') return byName.compare(a.display_name, b.display_name) || a.id - b.id
    if (sort === 'opened' && a.last_opened_at !== b.last_opened_at) {
      return (b.last_opened_at ?? '').localeCompare(a.last_opened_at ?? '')
    }
    return b.created_at.localeCompare(a.created_at) || b.id - a.id
  })
}

function ConnectionCard({ app, refresh, refreshing }: {
  app: InstanceCardData; refresh: () => void; refreshing: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [fallback, setFallback] = useState('')
  const [actionsOpen, setActionsOpen] = useState(false)
  const disabled = busy || refreshing
  const editLink = `/my-apps/${app.id}/edit`
  const pinLabel = app.is_pinned ? 'Unpin' : 'Pin'

  async function change(action: () => Promise<unknown>) {
    setActionsOpen(false)
    setBusy(true)
    setError(undefined)
    try {
      await action()
      refresh()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  function open() {
    const tab = window.open('about:blank', '_blank')
    if (tab) tab.opener = null
    setFallback('')
    void change(async () => {
      try {
        const launch = await api.openConnection(app.id)
        if (!tab || tab.closed) {
          setFallback(launch.url)
          return
        }
        const link = tab.document.createElement('a')
        link.href = launch.url
        link.rel = 'noreferrer'
        tab.document.body.append(link)
        link.click()
      } catch (failure) {
        tab?.close()
        throw failure
      }
    })
  }

  function remove() {
    if (window.confirm('Removing this app from VibeHub only removes the shortcut. Your application and its data will remain unchanged.')) {
      void change(() => api.removeConnection(app.id))
    }
  }

  return (
    <article className="connection-card">
      <div className="connection-header">
        <ConnectionIcon app={app} />
        <div className="connection-title">
          <h3>{app.display_name}</h3>
          {app.location_label && <p><MapPin size={13} aria-hidden="true" /> {app.location_label}</p>}
        </div>
        <div className="connection-menu"
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) setActionsOpen(false)
          }}
          onKeyDown={event => {
            if (event.key === 'Escape' && actionsOpen) {
              setActionsOpen(false)
              event.currentTarget.querySelector('button')?.focus()
            }
          }}>
          <button className="icon-button" type="button" aria-expanded={actionsOpen} disabled={disabled}
            aria-label={`Actions for ${app.display_name}`} onClick={() => setActionsOpen(value => !value)}>
            <MoreHorizontal size={19} aria-hidden="true" />
          </button>
          {actionsOpen && <div className="connection-menu-items">
            <button disabled={disabled} onClick={open}>Open</button>
            <Link to={editLink}>Edit</Link>
            <button disabled={disabled} onClick={() => void change(() => api.pinConnection(app.id, !app.is_pinned))}>{pinLabel}</button>
            <button className="remove-link" disabled={disabled} onClick={remove}>Remove from My Apps</button>
          </div>}
        </div>
      </div>
      {app.description && <p className="connection-description">{app.description}</p>}
      <Notice error={error} />
      {fallback && <a className="text-link" href={fallback} target="_blank" rel="noopener noreferrer">Continue to app</a>}
      <div className="connection-actions">
        <button className="button secondary" type="button" disabled={disabled} onClick={open} aria-label={`Open ${app.display_name}`}>
          Open <ArrowUpRight size={16} aria-hidden="true" />
        </button>
        <button className="icon-button" type="button" disabled={disabled} aria-pressed={app.is_pinned}
          onClick={() => void change(() => api.pinConnection(app.id, !app.is_pinned))}
          aria-label={`${pinLabel} ${app.display_name}`} title={pinLabel}>
          <Pin size={17} fill={app.is_pinned ? 'currentColor' : 'none'} aria-hidden="true" />
        </button>
      </div>
    </article>
  )
}

export function MyApps() {
  usePageTitle('My Apps')
  const all = useResource(api.myApps)
  const [sort, setSort] = useState<SortOrder>('opened')
  const apps = ordered(all.data ?? [], sort)
  const pinned = apps.filter(app => app.is_pinned)
  const others = apps.filter(app => !app.is_pinned)
  return (
    <div className="container page">
      <PageIntro title="My Apps" description="Your personal shortcuts to the apps you use.">
        <Link className="button primary" to="/my-apps/new"><Plus size={18} aria-hidden="true" /> Add App</Link>
      </PageIntro>
      {all.loading && !all.data && <Loading label="Loading My Apps…" />}
      {all.error && <ErrorState error={all.error} retry={all.retry} />}
      {all.data && (apps.length === 0 ? (
        <EmptyState icon={LayoutGrid} title="Connect your first app"
          description="Add the address of an app you already use on this device, your network, or the web." />
      ) : (
        <>
          <label className="field connection-sort"><span>Sort by</span>
            <select value={sort} onChange={event => setSort(event.target.value as SortOrder)}>
              <option value="opened">Recently opened</option><option value="name">Name</option><option value="added">Recently added</option>
            </select>
          </label>
          {pinned.length > 0 && <section className="connection-section" aria-labelledby="pinned-title">
            <h2 id="pinned-title"><Pin size={18} aria-hidden="true" /> Pinned</h2>
            <div className="connection-grid">{pinned.map(app => <ConnectionCard key={app.id} app={app} refresh={all.retry} refreshing={all.loading} />)}</div>
          </section>}
          {others.length > 0 && <section className="connection-section" aria-labelledby="all-apps-title">
            <h2 id="all-apps-title">All Apps</h2>
            <div className="connection-grid">{others.map(app => <ConnectionCard key={app.id} app={app} refresh={all.retry} refreshing={all.loading} />)}</div>
          </section>}
        </>
      ))}
    </div>
  )
}
