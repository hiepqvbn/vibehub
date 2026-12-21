import { LayoutGrid, Pin, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { api } from '../../api/client'
import type { InstanceCardData } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, PageIntro } from '../../components/Interface'
import { usePageTitle, useResource } from '../../utils/resources'
import { InstanceCard } from './InstanceCard'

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

export function MyApps() {
  usePageTitle('My Apps')
  const all = useResource(api.myApps)
  const { hash } = useLocation()
  const [sort, setSort] = useState<SortOrder>('opened')
  const apps = ordered(all.data ?? [], sort)
  const pinned = apps.filter(app => app.is_pinned)
  const others = apps.filter(app => !app.is_pinned)
  useEffect(() => {
    if (all.data && /^#installation-\d+$/.test(hash)) document.getElementById(hash.slice(1))?.focus()
  }, [all.data, hash])
  function card(app: InstanceCardData) {
    return <InstanceCard key={app.id} app={app} refresh={all.retry} refreshing={all.loading} />
  }
  return (
    <div className="container page">
      <PageIntro title="My Apps" description="Your shortcuts and installations.">
        <Link className="button primary" to="/my-apps/add"><Plus size={18} aria-hidden="true" /> Add App</Link>
      </PageIntro>
      {all.loading && !all.data && <Loading label="Loading My Apps…" />}
      {all.error && <ErrorState error={all.error} retry={all.retry} />}
      {all.data && (apps.length === 0 ? (
        <EmptyState icon={LayoutGrid} title="Add your first app"
          description="Browse Explore for apps or connect one you already use." />
      ) : (
        <>
          <label className="field connection-sort"><span>Sort by</span>
            <select value={sort} onChange={event => setSort(event.target.value as SortOrder)}>
              <option value="opened">Recently opened</option><option value="name">Name</option><option value="added">Recently added</option>
            </select>
          </label>
          {pinned.length > 0 && <section className="connection-section" aria-labelledby="pinned-title">
            <h2 id="pinned-title"><Pin size={18} aria-hidden="true" /> Pinned</h2>
            <div className="connection-grid">{pinned.map(card)}</div>
          </section>}
          {others.length > 0 && <section className="connection-section" aria-labelledby={pinned.length > 0 ? 'all-apps-title' : undefined}>
            {pinned.length > 0 && <h2 id="all-apps-title">Other apps</h2>}
            <div className="connection-grid">{others.map(card)}</div>
          </section>}
        </>
      ))}
    </div>
  )
}
