import { ArrowLeft, ArrowRight, SearchX, SlidersHorizontal } from 'lucide-react'
import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../../api/client'
import { EmptyState, ErrorState, Loading, PageIntro } from '../../components/Interface'
import { methods, platforms } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { useAuth } from '../auth/AuthContext'
import { AppGrid } from './AppCard'
import { useCatalog } from './CatalogContext'
import { SearchForm } from './SearchForm'

type Filter = 'q' | 'category' | 'tag' | 'method' | 'platform' | 'sort' | 'page' | 'installable'

function SelectFilter({ label, name, value, options, set }: {
  label: string
  name: Filter
  value: string
  options: Array<[string, string]>
  set: (field: Filter, value: string) => void
}) {
  return (
    <label className="field filter-field">
      <span>{label}</span>
      <select value={value} onChange={event => set(name, event.target.value)}>
        {value && !options.some(option => option[0] === value) && <option value={value}>{value}</option>}
        {options.map(([key, text]) => <option value={key} key={key}>{text}</option>)}
      </select>
    </label>
  )
}

export default function Explore() {
  usePageTitle('Explore apps')
  const catalog = useCatalog()
  const { account } = useAuth()
  const [params, setParams] = useSearchParams()
  const q = (params.get('q') ?? '').slice(0, 160)
  const rawCategory = params.get('category') ?? ''
  const category = rawCategory.length <= 64 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(rawCategory) ? rawCategory : ''
  const tag = (params.get('tag') ?? '').slice(0, 40)
  const rawMethod = params.get('method') ?? ''
  const method = Object.hasOwn(methods, rawMethod) ? rawMethod : ''
  const rawPlatform = params.get('platform') ?? ''
  const platform = Object.hasOwn(platforms, rawPlatform) ? rawPlatform : ''
  const sort = params.get('sort') === 'name' ? 'name' : 'recent'
  const rawPage = Number(params.get('page') ?? 1)
  const page = Number.isInteger(rawPage) && rawPage > 0 && rawPage <= 10000 ? rawPage : 1
  const canInstall = catalog.data?.installation_eligible
  const installable = canInstall && params.get('installable') === 'true' ? 'true' : ''
  const filters = { q, category, tag, method, platform, sort, page: String(page), installable }
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value)).toString()
  const load = useCallback((signal: AbortSignal) => api.apps(new URLSearchParams(query), signal), [query, account?.id])
  const apps = useResource(load)
  const hasFilters = Boolean(q || category || tag || method || platform || installable)
  const hasChanges = hasFilters || sort !== 'recent' || page !== 1
  const total = apps.data?.total
  const pages = Math.max(1, Math.ceil((total ?? 0) / (apps.data?.size ?? 12)))

  function setFilter(field: Filter, next: string) {
    setParams(current => {
      const updated = new URLSearchParams(current)
      if (field !== 'page') updated.delete('page')
      if (!next || (field === 'sort' && next === 'recent') || (field === 'page' && next === '1')) {
        updated.delete(field)
      } else {
        updated.set(field, next)
      }
      return updated
    })
  }

  return (
    <div className="container page">
      <PageIntro title="Explore apps" description="Find something useful for the way you live and work." />
      <div className="explore-search"><SearchForm key={q} value={q} onSearch={value => setFilter('q', value)} /></div>
      <section className="filter-panel" aria-label="Filter applications">
        <div className="filter-heading">
          <span><SlidersHorizontal size={17} aria-hidden="true" /> Filters</span>
          {hasChanges && <button className="text-link" onClick={() => setParams({})}>Clear filters</button>}
        </div>
        <div className="filter-grid">
          <SelectFilter label="Category" name="category" value={category} set={setFilter} options={[
            ['', 'All categories'], ...(catalog.data?.categories ?? []).map(item => [item.slug, item.name] as [string, string]),
          ]} />
          <SelectFilter label="Tag" name="tag" value={tag} set={setFilter} options={[
            ['', 'All tags'], ...(catalog.data?.tags ?? []).map(item => [item, item] as [string, string]),
          ]} />
          <SelectFilter label="How to use it" name="method" value={method} set={setFilter} options={[
            ['', 'All methods'], ...Object.entries(methods),
          ]} />
          <SelectFilter label="Platform" name="platform" value={platform} set={setFilter} options={[
            ['', 'All platforms'], ...Object.entries(platforms),
          ]} />
          <SelectFilter label="Sort by" name="sort" value={sort} set={setFilter} options={[
            ['recent', 'Recently added'], ['name', 'Name A–Z'],
          ]} />
        </div>
        {canInstall && <label className="checkbox-option installable-filter">
          <input type="checkbox" checked={!!installable} onChange={event => setFilter('installable', event.target.checked ? 'true' : '')} />
          Installable on this Mac
        </label>}
      </section>
      {catalog.error && <ErrorState error={catalog.error} retry={catalog.retry} />}
      {apps.loading && <Loading label="Finding apps…" />}
      {apps.error && <ErrorState error={apps.error} retry={apps.retry} />}
      {apps.data && (
        <section className="results" aria-label="Application results">
          <div className="results-heading" role="status">
            {total} {total === 1 ? 'app' : 'apps'}{q && <> for <strong>“{q}”</strong></>}
          </div>
          {apps.data.items.length ? <AppGrid apps={apps.data.items} /> : (
            <EmptyState
              icon={SearchX}
              title={page > pages ? 'This page is empty' : hasFilters ? 'No apps match this search' : 'The catalog is getting ready'}
              description={page > pages
                ? 'Go back to the first page to see the available results.'
                : hasFilters ? 'Try a shorter search or remove a filter.' : 'Apps will appear here after a listing is published.'}
            >
              {page > pages ? <button className="button secondary" onClick={() => setFilter('page', '1')}>First page</button>
                : hasFilters && <button className="button secondary" onClick={() => setParams({})}>Show all apps</button>}
            </EmptyState>
          )}
          {pages > 1 && page <= pages && (
            <nav className="pagination" aria-label="Result pages">
              <button className="button secondary" disabled={page === 1} onClick={() => setFilter('page', String(page - 1))}>
                <ArrowLeft size={16} aria-hidden="true" /> Previous
              </button>
              <span>{page} of {pages}</span>
              <button className="button secondary" disabled={page >= pages} onClick={() => setFilter('page', String(page + 1))}>
                Next <ArrowRight size={16} aria-hidden="true" />
              </button>
            </nav>
          )}
        </section>
      )}
    </div>
  )
}
