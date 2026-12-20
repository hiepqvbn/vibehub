import { ClipboardCheck, Download, Eye, ExternalLink, Star } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api } from '../../api/client'
import type { AppInput, ManagedApp, ModerationAction, StudioAction, Transition } from '../../api/contracts'
import { BackLink, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { transitions } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { useCatalog } from '../catalog/CatalogContext'
import { ListingView } from '../catalog/Detail'
import { useInstallOptions } from '../my-apps/InstallPackages'
import { ListingForm } from './ListingForm'
import { StatusBadge } from './Workspace'

const confirmations: Record<Transition, string> = {
  submit: 'Submitted for review.', withdraw: 'Submission withdrawn.', publish: 'Application published.',
  reject: 'Submission rejected.', archive: 'Application archived.', restore: 'Draft restored.',
}

function PrivateInstallation({ listingId }: { listingId: number }) {
  const options = useInstallOptions({ listingId })
  if (options.data?.packages.some(item => item.available)) return (
    <Link className="button secondary" to={`/my-apps/install/studio/${listingId}`}>
      <Download size={16} aria-hidden="true" /> Install privately
    </Link>
  )
  if (options.error) return <button className="text-link" type="button" onClick={options.retry}>Retry installation check</button>
  if (!options.data) return null
  const reason = options.data.reason || options.data.packages[0]?.reason || 'No approved local package is linked to this listing.'
  return <p className="connection-hint">{reason}</p>
}

function MetadataImport({ busy, onImport }: { busy: boolean; onImport: (data: object) => void }) {
  const [error, setError] = useState<unknown>()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    try {
      const data: unknown = JSON.parse(String(new FormData(event.currentTarget).get('metadata')))
      if (typeof data !== 'object' || data === null || Array.isArray(data)) throw new Error()
      setError(undefined)
      onImport(data)
    } catch {
      setError(new Error('Enter a JSON object with your listing details.'))
    }
  }

  return (
    <details className="editor-panel metadata-import">
      <summary>Import listing metadata</summary>
      <form className="form-stack" onSubmit={submit}>
        <label className="field"><span>Listing metadata (JSON)</span>
          <textarea name="metadata" rows={4} maxLength={30000} required disabled={busy}
            placeholder={'{ "name": "My application" }'} spellCheck={false} />
        </label>
        <Notice error={error} />
        <button type="submit" className="button secondary" disabled={busy}>Import as private draft</button>
      </form>
    </details>
  )
}

function EditorWorkspace({ initial, admin, refresh }: { initial?: ManagedApp; admin: boolean; refresh?: () => void }) {
  const [app, setApp] = useState(initial)
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [message, setMessage] = useState('')
  const [rejecting, setRejecting] = useState(false)
  const [reviewNote, setReviewNote] = useState('')
  const navigate = useNavigate()
  const location = useLocation()
  const importedDraft: AppInput | undefined = initial ? undefined : location.state?.importDraft
  const catalog = useCatalog()
  const title = app?.name ?? 'Create application'
  usePageTitle(title)

  async function commit(call: () => Promise<ManagedApp>, success: string) {
    setBusy(true)
    setError(undefined)
    setMessage('')
    try {
      const updated = await call()
      catalog.retry()
      setApp(updated)
      setDirty(false)
      setRejecting(false)
      setReviewNote('')
      setMessage(success)
      if (!app) navigate(`/studio/apps/${updated.id}`, { replace: true, state: { created: true } })
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  function save(payload: AppInput) {
    return commit(
      () => {
        if (!app) return api.createApp(payload)
        const change = { ...payload, revision: app.revision }
        return admin ? api.editCatalogApp(app.id, change) : api.saveApp(app.id, change)
      },
      app ? 'Changes saved.' : 'Draft saved.',
    )
  }

  function confirmArchive() {
    return window.confirm('Archive this listing? Its owner can restore it as a draft later.')
  }

  function ownerAction(action: StudioAction) {
    if (!app || (action === 'archive' && !confirmArchive())) return
    void commit(() => api.transition(app.id, app.revision, action), confirmations[action])
  }

  function adminAction(action: ModerationAction) {
    if (!app || (action === 'archive' && !confirmArchive())) return
    void commit(() => api.moderate(app.id, app.revision, action, reviewNote.trim()), confirmations[action])
  }

  const archived = app?.status === 'archived'
  const pending = app?.status === 'pending_review'
  const published = app?.status === 'published'
  const canEdit = admin ? published : !archived && !pending
  const canSubmit = app?.status === 'draft' || app?.status === 'rejected'
  const created = location.state?.created === true
  const index = admin ? '/admin/apps' : '/studio'
  const preview = app && (admin ? `/admin/apps/${app.id}/preview` : `/studio/apps/${app.id}/preview`)
  return (
    <>
      <BackLink to={admin && pending ? '/admin/review' : index}>{admin && pending ? 'Back to review queue' : 'Back to applications'}</BackLink>
      <PageIntro title={title} description={!app ? (importedDraft
        ? 'Review the imported details, then save your private draft.'
        : 'Start with an app name. Add details whenever you’re ready to share.') : undefined}>
        {app && <StatusBadge status={app.status} />}
      </PageIntro>
      {app?.review_note && <Notice><strong>Review feedback</strong><p>{app.review_note}</p></Notice>}
      {published && !admin && <Notice>Saving changes returns this listing to private draft until its next approval.</Notice>}
      <div className="editor-layout">
        <div>
          {canEdit && catalog.error && <ErrorState error={catalog.error} retry={catalog.retry} />}
          {canEdit && catalog.data && <ListingForm
            key={app?.revision ?? location.key} data={app ?? importedDraft} categories={catalog.data.categories}
            categoryId={app?.category?.id ?? importedDraft?.category_id}
            busy={busy} onSave={save} onChange={() => setDirty(true)}
          />}
          {canEdit && !catalog.data && !catalog.error && <Loading label="Loading listing form…" />}
          {!app && !importedDraft && <MetadataImport busy={busy} onImport={body => void commit(() => api.importListing(body), 'Draft saved.')} />}
          {app && !canEdit && <ListingView app={app} preview titleHidden />}
        </div>
        <aside className="editor-actions">
          <div className="editor-panel form-stack">
            <h2>{admin ? 'Moderation' : 'Listing actions'}</h2>
            <Notice error={error} />
            {error instanceof ApiError && error.status === 409 && refresh && (
              <button type="button" className="text-link" onClick={refresh}>Reload listing</button>
            )}
            {!error && (message || created) && <Notice>{message || 'Draft saved.'}</Notice>}
            {canEdit && <button className="button primary" type="submit" form="listing-form" disabled={busy || !catalog.data}>
              {busy ? 'Working…' : app ? 'Save changes' : 'Save draft'}
            </button>}
            {app && <>
              {dirty && <p>Save your changes before updating the listing status.</p>}
              {preview && canEdit && !dirty && <Link className="button secondary" to={preview}>
                <Eye size={17} aria-hidden="true" /> Preview listing
              </Link>}
              {published && <Link className="button secondary" to={`/apps/${app.slug}`} target="_blank" rel="noopener">
                <ExternalLink size={16} aria-hidden="true" /> View public listing
              </Link>}
              {!admin && !archived && <PrivateInstallation listingId={app.id} />}
              {!admin && <Link className="button secondary" to="/studio/import"
                state={{ listingId: app.id, repository: app.links.repository }}>
                <ClipboardCheck size={16} aria-hidden="true" /> Check compatibility
              </Link>}
              {!admin && canSubmit && <button className="button secondary" disabled={busy || dirty}
                onClick={() => ownerAction('submit')}>{transitions.submit}</button>}
              {!admin && pending && <button className="button secondary" disabled={busy}
                onClick={() => ownerAction('withdraw')}>{transitions.withdraw}</button>}
              {!admin && archived && <button className="button secondary" disabled={busy}
                onClick={() => ownerAction('restore')}>{transitions.restore}</button>}
              {admin && pending && <>
                <button className="button primary" disabled={busy} onClick={() => adminAction('publish')}>{transitions.publish}</button>
                {rejecting ? <form className="form-stack" onSubmit={event => { event.preventDefault(); adminAction('reject') }}>
                  <label className="field"><span>Review feedback</span>
                    <textarea value={reviewNote} required maxLength={1500} rows={3} onChange={event => setReviewNote(event.target.value)} />
                  </label>
                  <button className="button danger" type="submit" disabled={busy || !reviewNote.trim()}>Reject submission</button>
                  <button className="text-link" type="button" onClick={() => setRejecting(false)}>Cancel</button>
                </form> : <button className="button secondary" disabled={busy} onClick={() => setRejecting(true)}>{transitions.reject}</button>}
              </>}
              {admin && published && <button className="button secondary" disabled={busy || dirty} onClick={() => void commit(
                () => api.feature(app.id, app.revision, !app.is_featured),
                app.is_featured ? 'Application unfeatured.' : 'Application featured.',
              )}>
                <Star size={16} aria-hidden="true" />{app.is_featured ? 'Unfeature app' : 'Feature app'}
              </button>}
              {!archived && <button className="button danger" disabled={busy || dirty}
                onClick={() => admin ? adminAction('archive') : ownerAction('archive')}>{transitions.archive}</button>}
            </>}
          </div>
        </aside>
      </div>
    </>
  )
}

export function Editor({ admin = false, isNew = false }: { admin?: boolean; isNew?: boolean }) {
  if (isNew) return <EditorWorkspace admin={false} />
  return <ExistingEditor admin={admin} />
}

function useListing(admin: boolean) {
  const { id = '' } = useParams()
  const load = useCallback((signal: AbortSignal) => (admin ? api.moderationApp : api.managedApp)(id, signal), [admin, id])
  return useResource(load)
}

function ExistingEditor({ admin }: { admin: boolean }) {
  const result = useListing(admin)
  if (result.loading) return <Loading label="Loading listing…" />
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  return result.data ? <EditorWorkspace
    key={`${result.data.id}:${result.data.revision}`} initial={result.data} admin={admin} refresh={result.retry}
  /> : null
}

export function Preview({ admin = false }: { admin?: boolean }) {
  const result = useListing(admin)
  usePageTitle('Listing preview')
  if (result.loading) return <Loading label="Loading preview…" />
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  if (!result.data) return null
  return (
    <>
      <BackLink to={`${admin ? '/admin' : '/studio'}/apps/${result.data.id}`}>Back to editor</BackLink>
      <div className="preview-status"><span>Listing preview</span><StatusBadge status={result.data.status} /></div>
      <ListingView app={result.data} preview />
    </>
  )
}
