import { Bookmark, Compass } from 'lucide-react'
import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { AppCardData } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, PageIntro } from '../../components/Interface'
import { usePageTitle, useResource } from '../../utils/resources'
import { AppGrid } from '../catalog/AppCard'
import { useSaved } from './SavedContext'

function SavedList({ slugs, remove }: { slugs: string[]; remove: (slugs: string[]) => void }) {
  const load = useCallback(async (signal: AbortSignal) => {
    const batches: Array<Promise<AppCardData[]>> = []
    for (let offset = 0; offset < slugs.length; offset += 48) {
      const query = new URLSearchParams({ size: '48' })
      slugs.slice(offset, offset + 48).forEach(slug => query.append('slugs', slug))
      batches.push(api.apps(query, signal).then(result => result.items))
    }
    const bySlug = new Map((await Promise.all(batches)).flat().map(app => [app.slug, app]))
    const apps = slugs.flatMap(slug => {
      const app = bySlug.get(slug)
      return app ? [app] : []
    })
    return { apps, unavailable: slugs.filter(slug => !bySlug.has(slug)) }
  }, [slugs])
  const result = useResource(load)

  if (result.loading) return <Loading label="Loading saved apps…" />
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  if (!result.data) return null
  const { apps, unavailable } = result.data
  return (
    <>
      {unavailable.length > 0 && (
        <div className="saved-unavailable">
          <span>{unavailable.length === 1 ? 'One saved app is unavailable.' : `${unavailable.length} saved apps are unavailable.`}</span>
          <button className="text-link" onClick={() => remove(unavailable)}>Remove unavailable bookmarks</button>
        </div>
      )}
      {apps.length > 0 && <AppGrid apps={apps} />}
    </>
  )
}

export default function SavedPage() {
  usePageTitle('Saved apps')
  const { saved, remove } = useSaved()
  return (
    <div className="container page">
      <PageIntro title="Saved apps" description="Keep useful finds handy. Your bookmarks are saved in this browser." />
      {saved.length ? <SavedList slugs={saved} remove={remove} /> : (
        <EmptyState icon={Bookmark} title="Save something for later" description="Use the bookmark icon on any app to find it here again.">
          <Link className="button primary" to="/explore"><Compass size={17} aria-hidden="true" /> Explore apps</Link>
        </EmptyState>
      )}
    </div>
  )
}
