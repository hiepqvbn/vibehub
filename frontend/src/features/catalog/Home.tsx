import { ArrowRight, ArrowUpRight, Boxes } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import { EmptyState, ErrorState, Loading } from '../../components/Interface'
import { usePageTitle, useResource } from '../../utils/resources'
import { AppGrid, CategoryGlyph } from './AppCard'
import { useCatalog } from './CatalogContext'
import { SearchForm } from './SearchForm'

const suggestions = ['Track my belongings', 'Record baby feeding', 'Manage my expenses']

function exploreLink(query: string) {
  return query ? `/explore?${new URLSearchParams({ q: query })}` : '/explore'
}

async function homeApps(signal: AbortSignal) {
  const [featured, recent] = await Promise.all([
    api.apps(new URLSearchParams({ featured: 'true', size: '3' }), signal),
    api.apps(new URLSearchParams({ size: '6' }), signal),
  ])
  const featuredSlugs = new Set(featured.items.map(app => app.slug))
  return { featured: featured.items, recent: recent.items.filter(app => !featuredSlugs.has(app.slug)).slice(0, 3) }
}

export default function Home() {
  usePageTitle('')
  const navigate = useNavigate()
  const catalog = useCatalog()
  const apps = useResource(homeApps)
  return (
    <div className="container home">
      <section className="hero">
        <div className="hero-copy">
          <h1>Find an app that <span>fits your life.</span></h1>
          <p>Discover useful apps made by people who needed them too.</p>
          <SearchForm onSearch={query => navigate(exploreLink(query))} />
          <div className="hero-suggestions" aria-label="Try a search">
            {suggestions.map(suggestion => (
              <Link key={suggestion} to={exploreLink(suggestion)}>{suggestion}</Link>
            ))}
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <img src="/everyday-apps.webp" width="840" height="560" alt="" fetchPriority="high" />
        </div>
      </section>

      <section className="home-section" aria-labelledby="browse-categories">
        <div className="section-heading"><h2 id="browse-categories">Browse by everyday needs</h2></div>
        {catalog.loading && !catalog.data && <Loading label="Loading categories…" />}
        {catalog.error && <ErrorState error={catalog.error} retry={catalog.retry} />}
        {catalog.data && <div className="category-grid">
          {catalog.data.categories.map(category => (
            <Link className={`category-tile theme-${category.icon}`} key={category.id} to={`/explore?category=${category.slug}`}>
              <span className="category-glyph"><CategoryGlyph icon={category.icon} /></span>
              <div className="category-copy"><strong>{category.name}</strong><span>{category.description}</span></div>
            </Link>
          ))}
        </div>}
      </section>

      {apps.loading && <Loading label="Loading apps…" />}
      {apps.error && <ErrorState error={apps.error} retry={apps.retry} />}
      {apps.data && <>
        {(apps.data.featured.length > 0 || apps.data.recent.length === 0) && (
          <section className="home-section" aria-labelledby="featured">
            <div className="section-heading">
              <h2 id="featured">Featured apps</h2>
              <Link className="text-link" to="/explore">View all apps <ArrowRight size={16} aria-hidden="true" /></Link>
            </div>
            {apps.data.featured.length ? <AppGrid apps={apps.data.featured} /> : (
              <EmptyState
                icon={Boxes} title="The catalog is getting ready"
                description="Published apps will appear here. In the meantime, you can explore the categories."
              />
            )}
          </section>
        )}
        {apps.data.recent.length > 0 && (
          <section className="home-section" aria-labelledby="recent">
            <div className="section-heading">
              <h2 id="recent">Recently added</h2>
              {!apps.data.featured.length && <Link className="text-link" to="/explore">View all apps <ArrowRight size={16} aria-hidden="true" /></Link>}
            </div>
            <AppGrid apps={apps.data.recent} />
          </section>
        )}
      </>}
      <div className="creator-note">
        <p>Have a useful app to share?</p>
        <Link className="text-link" to="/creator">For creators <ArrowUpRight size={15} aria-hidden="true" /></Link>
      </div>
    </div>
  )
}
