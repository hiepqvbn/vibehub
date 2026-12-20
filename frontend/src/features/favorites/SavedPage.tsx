import { Bookmark, Compass } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { usePageTitle } from '../../utils/resources'
import { AppGrid } from '../catalog/AppCard'
import { useCatalog } from '../catalog/CatalogContext'
import { useAuth } from '../auth/AuthContext'
import { useSaved } from './SavedContext'

function legacyBookmarks(key: string): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(key) ?? '[]')
    if (Array.isArray(value)) {
      return [...new Set(value.filter(
        (slug): slug is string => typeof slug === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) && slug.length <= 64,
      ))]
    }
  } catch {
    // Storage may be disabled or contain invalid data from an old version.
  }
  return []
}

function ImportBookmarks({ storageKey, accountId }: { storageKey: string; accountId: number }) {
  const [legacy, setLegacy] = useState(() => legacyBookmarks(storageKey))
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState<unknown>()
  const saved = useSaved()

  async function importBookmarks() {
    setBusy(true)
    setError(undefined)
    try {
      let imported = 0
      let available = 0
      for (let offset = 0; offset < legacy.length; offset += 200) {
        const result = await api.importSaved(accountId, legacy.slice(offset, offset + 200))
        imported += result.imported
        available += result.available
      }
      const remaining = legacyBookmarks(storageKey).filter(slug => !legacy.includes(slug))
      try {
        if (remaining.length) localStorage.setItem(storageKey, JSON.stringify(remaining))
        else localStorage.removeItem(storageKey)
      } catch {
        // The account import succeeded even if the browser cannot clear local storage.
      }
      setLegacy(remaining)
      setMessage(available
        ? (imported === 1 ? 'Imported one bookmark.' : imported ? 'Imported ' + imported + ' bookmarks.' : 'These bookmarks are already saved.')
        : 'The bookmarks refer to listings that are currently unavailable.')
    } catch (failure) {
      setError(failure)
    } finally {
      saved.retry()
      setBusy(false)
    }
  }

  return (
    <>
      {legacy.length > 0 && (
        <div className="saved-unavailable">
          <span>Import available bookmarks from this browser into your account.</span>
          <button className="button secondary compact" disabled={busy} type="button" onClick={() => void importBookmarks()}>
            {busy ? 'Importing…' : 'Import browser bookmarks'}
          </button>
        </div>
      )}
      <Notice error={error}>{message}</Notice>
    </>
  )
}

export default function SavedPage() {
  usePageTitle('Saved apps')
  const saved = useSaved()
  const { account } = useAuth()
  const catalog = useCatalog()
  const storageKey = catalog.data?.demo ? 'vibehub.demo.saved.v1' : 'vibehub.saved.v1'

  return (
    <div className="container page">
      <PageIntro title="Saved apps" description="Keep catalog apps handy for later." />
      {account && catalog.data && <ImportBookmarks key={storageKey} storageKey={storageKey} accountId={account.id} />}
      {saved.loading && !saved.apps.length && <Loading label="Loading saved apps…" />}
      {saved.error && <ErrorState error={saved.error} retry={saved.retry} />}
      {saved.apps.length > 0 && <AppGrid apps={saved.apps} />}
      {!saved.loading && !saved.error && !saved.apps.length && (
        <EmptyState icon={Bookmark} title="Save something for later" description="Use the bookmark icon on an app to find it here again.">
          <Link className="button primary" to="/explore"><Compass size={17} aria-hidden="true" /> Explore apps</Link>
        </EmptyState>
      )}
    </div>
  )
}
