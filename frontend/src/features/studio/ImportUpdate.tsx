import { useCallback, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { ImportField, ImportPreview } from '../../api/contracts'
import { ErrorState, Loading, Notice } from '../../components/Interface'
import { packageReview, statuses } from '../../copy'
import { useResource } from '../../utils/resources'

const fields: Array<[ImportField, string]> = [
  ['name', 'Name'], ['short_description', 'Short description'], ['description', 'Overview'],
  ['version', 'Listing version'], ['license', 'License'], ['tags', 'Tags'],
  ['repository', 'GitHub URL'], ['download', 'Download URL'],
]

export function ImportUpdate({ id, preview, linkRepository, canTrack }: {
  id: number; preview: ImportPreview; linkRepository: boolean; canTrack: boolean
}) {
  const navigate = useNavigate()
  const load = useCallback((signal: AbortSignal) => api.managedApp(String(id), signal), [id])
  const result = useResource(load)
  const listing = result.data
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const canEdit = listing?.status === 'draft' || listing?.status === 'rejected'
  const draft = preview.draft
  const changes = canEdit && draft && listing ? fields.flatMap(([key, label]) => {
    const link = key === 'repository' || key === 'download'
    const current = link ? listing.links[key] : listing[key]
    const value = link ? draft.links[key] : draft[key]
    if (!value?.length || String(value) === String(current ?? '')) return []
    return [{ key, label, value: String(value), current: String(current || 'Empty') }]
  }) : []

  async function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!listing || busy) return
    const form = new FormData(event.currentTarget, (event.nativeEvent as SubmitEvent).submitter)
    const selected = form.getAll('fields') as ImportField[]
    const track = form.has('track_build')
    setBusy(true)
    setError(undefined)
    try {
      const updated = await api.applyImport(id, {
        preview_id: preview.preview_id, revision: listing.revision, link_repository: linkRepository, fields: selected, track_build: track,
      })
      navigate(`/studio/apps/${updated.id}`, { state: { inspectionSaved: true, buildTracked: track } })
    } catch (failure) {
      setError(failure)
      setBusy(false)
    }
  }

  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  if (!listing) return <Loading label="Loading the current listing…" />
  if (listing.status === 'archived') return <Notice>Restore this listing in Studio before updating its inspection.</Notice>
  return (
    <form className="form-stack" onSubmit={apply}>
      <p><strong>{listing.name}</strong> · {statuses[listing.status]}</p>
      {canEdit && changes.length > 0 && <fieldset className="form-stack" disabled={busy}>
        <legend>Choose which listing fields to update</legend>
        {changes.map(({ key, label, value, current }) => <label className="import-change" key={key}>
          <span className="checkbox-option"><input type="checkbox" name="fields" value={key} /> Update {label}</span>
          <span><strong>Current</strong> {current}</span>
          <span><strong>From import</strong> {value}</span>
        </label>)}
      </fieldset>}
      {!canEdit && <p className="connection-hint">
        The compatibility report can be updated here. Listing edits use the existing review process.
      </p>}
      {linkRepository && <p className="connection-hint">Confirm that this repository belongs with the selected Studio listing.</p>}
      <Notice error={error} />
      {Boolean(error) && <button type="button" className="text-link" onClick={result.retry}>Reload current listing</button>}
      <button type="submit" className={`button ${canTrack ? 'secondary' : 'primary'}`} disabled={busy}>
        {linkRepository ? 'Link repository and save inspection'
          : preview.repository ? 'Update existing application' : 'Save compatibility report'}
      </button>
      {canTrack && <button type="submit" name="track_build" value="yes" className="button primary" disabled={busy}>
        {packageReview.track}
      </button>}
    </form>
  )
}
