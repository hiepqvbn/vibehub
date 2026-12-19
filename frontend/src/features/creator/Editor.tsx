import { Eye, ExternalLink, Save, Star } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api } from '../../api/client'
import type { AppInput, ManagedApp, Transition } from '../../api/contracts'
import { BackLink, EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { transitions } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { useCatalog } from '../catalog/CatalogContext'
import { ListingView } from '../catalog/Detail'
import { ListingForm } from './ListingForm'
import { StatusBadge } from './Workspace'

function EditorWorkspace({ initial, admin, refresh }: { initial?: ManagedApp; admin: boolean; refresh?: () => void }) {
  const index = admin ? '/admin' : '/creator'
  const [app, setApp] = useState(initial)
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [message, setMessage] = useState('')
  const [rejecting, setRejecting] = useState(false)
  const [reviewNote, setReviewNote] = useState('')
  const navigate = useNavigate()
  const location = useLocation()
  const catalog = useCatalog()
  const title = app?.name ?? 'Add application'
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
      if (!app) navigate(`${index}/apps/${updated.id}`, { replace: true, state: { created: true } })
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  function save(payload: AppInput) {
    return commit(
      () => app ? api.saveApp(app.id, { ...payload, revision: app.revision }) : api.createApp(payload),
      app ? 'Changes saved.' : 'Draft saved.',
    )
  }

  function changeStatus(action: Transition) {
    if (!app) return
    if (action === 'archive' && !window.confirm('Archive this listing? You can restore it as a draft later.')) return
    const confirmations: Record<Transition, string> = {
      submit: 'Submitted for review.', publish: 'Application published.', reject: 'Submission rejected.',
      archive: 'Application archived.', restore: 'Draft restored.',
    }
    return commit(() => api.transition(app.id, app.revision, action, reviewNote), confirmations[action])
  }

  const archived = app?.status === 'archived'
  const published = app?.status === 'published'
  const canReview = app?.status === 'draft' || app?.status === 'rejected'
  const hasCreated = location.state?.created === true
  return (
    <>
      <BackLink to={index}>Back to applications</BackLink>
      <PageIntro title={title} description={app ? 'Edit the information visitors see on this listing.' : 'Start with the basics. You can add the other details before review.'}>
        {app && <StatusBadge status={app.status} />}
      </PageIntro>
      {app?.review_note && <Notice><strong>Review feedback</strong><p>{app.review_note}</p></Notice>}
      {published && !admin && <Notice>Saving changes moves this listing to draft. It will appear in Explore again after approval.</Notice>}
      {catalog.error && <ErrorState error={catalog.error} retry={catalog.retry} />}
      <div className="editor-layout">
        <div>
          {archived ? <EmptyState title="This listing is archived" description="Restore it to draft to make changes." /> :
            catalog.data ? <ListingForm
              key={app?.revision ?? 'new'} app={app} categories={catalog.data.categories}
              busy={busy} onSave={save} onChange={() => setDirty(true)}
            /> : <Loading label="Loading listing form…" />}
        </div>
        <aside className="editor-actions">
          <div className="editor-panel form-stack">
            <h2>Publishing</h2>
            <Notice error={error} />
            {error instanceof ApiError && error.status === 409 && refresh && (
              <button type="button" className="text-link" onClick={refresh}>Reload listing</button>
            )}
            {!error && (message || hasCreated) && <Notice>{message || 'Draft saved.'}</Notice>}
            {!app && <p>Save a draft to preview it or send it for review.</p>}
            {!archived && <button className="button primary" type="submit" form="listing-form" disabled={busy || !catalog.data}>
              <Save size={16} aria-hidden="true" /> {app ? 'Save changes' : 'Save draft'}
            </button>}
            {app && <>
              {dirty ? <p>Save changes to preview or update the listing status.</p> : (
                <Link className="button secondary" to={`${index}/apps/${app.id}/preview`}>
                  <Eye size={17} aria-hidden="true" /> Preview listing
                </Link>
              )}
              {published && <Link className="button secondary" to={`/apps/${app.slug}`} target="_blank" rel="noopener">
                <ExternalLink size={16} aria-hidden="true" /> View public listing
              </Link>}
              {canReview && !admin && <button className="button secondary" disabled={busy || dirty} onClick={() => changeStatus('submit')}>{transitions.submit}</button>}
              {admin && (canReview || app.status === 'pending_review') && (
                <button className="button secondary" disabled={busy || dirty} onClick={() => changeStatus('publish')}>{transitions.publish}</button>
              )}
              {admin && app.status === 'pending_review' && (
                rejecting ? <div className="form-stack">
                  <label className="field"><span>Review feedback (optional)</span>
                    <textarea value={reviewNote} maxLength={1500} rows={3} onChange={event => setReviewNote(event.target.value)} />
                  </label>
                  <button className="button danger" disabled={busy || dirty} onClick={() => changeStatus('reject')}>Reject submission</button>
                </div> : <button className="button secondary" disabled={busy || dirty} onClick={() => setRejecting(true)}>{transitions.reject}</button>
              )}
              {admin && published && (
                <button className="button secondary" disabled={busy || dirty} onClick={() => commit(
                  () => api.feature(app.id, app.revision, !app.is_featured),
                  app.is_featured ? 'Application unfeatured.' : 'Application featured.',
                )}>
                  <Star size={16} aria-hidden="true" />{app.is_featured ? 'Unfeature app' : 'Feature app'}
                </button>
              )}
              {archived ? <button className="button secondary" disabled={busy} onClick={() => changeStatus('restore')}>{transitions.restore}</button>
                : <button className="button danger" disabled={busy || dirty} onClick={() => changeStatus('archive')}>{transitions.archive}</button>}
            </>}
          </div>
        </aside>
      </div>
    </>
  )
}

export function Editor({ admin = false, isNew = false }: { admin?: boolean; isNew?: boolean }) {
  if (isNew) return <EditorWorkspace admin={admin} />
  return <ExistingEditor admin={admin} />
}

function useListing() {
  const { id = '' } = useParams()
  const load = useCallback((signal: AbortSignal) => api.managedApp(id, signal), [id])
  return useResource(load)
}

function ExistingEditor({ admin }: { admin: boolean }) {
  const result = useListing()
  if (result.loading) return <Loading label="Loading listing…" />
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  return result.data ? <EditorWorkspace
    key={`${result.data.id}:${result.data.revision}`} initial={result.data} admin={admin} refresh={result.retry}
  /> : null
}

export function Preview({ admin = false }: { admin?: boolean }) {
  const result = useListing()
  usePageTitle('Listing preview')
  if (result.loading) return <Loading label="Loading preview…" />
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  if (!result.data) return null
  return (
    <>
      <BackLink to={`${admin ? '/admin' : '/creator'}/apps/${result.data.id}`}>Back to editor</BackLink>
      <div className="preview-status"><span>Listing preview</span><StatusBadge status={result.data.status} /></div>
      <ListingView app={result.data} preview />
    </>
  )
}
