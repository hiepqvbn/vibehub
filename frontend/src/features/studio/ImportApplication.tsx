import { ArrowRight, FileInput } from 'lucide-react'
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { ImportPreview, ManifestProfile, SourcePin } from '../../api/contracts'
import { BackLink, Loading, Notice, PageIntro } from '../../components/Interface'
import { manifestProfiles, packageReview, studioImport } from '../../copy'
import { usePageTitle } from '../../utils/resources'
import { CompatibilityPanel, IntegrationPrompt } from './ImportReport'
import { ImportUpdate } from './ImportUpdate'

type Source = 'github' | 'manifest'
const manifestLimit = 64 * 1024

function DraftPreview({ preview, separate }: { preview: ImportPreview; separate: boolean }) {
  const [useHomepage, setUseHomepage] = useState(false)
  const draft = preview.draft
  if (!draft) return null
  const details = useHomepage && preview.homepage
    ? { ...draft, links: { ...draft.links, live: preview.homepage } }
    : draft

  return (
    <section className="editor-panel form-stack" aria-labelledby="draft-preview">
      <h2 id="draft-preview">Draft preview</h2>
      <div>
        <h3>{draft.name}</h3>
        {draft.short_description && <p className="connection-hint">{draft.short_description}</p>}
      </div>
      {draft.links.repository && <a className="text-link" href={draft.links.repository} target="_blank" rel="noopener noreferrer">
        View GitHub repository
      </a>}
      {preview.homepage && (
        <div className="form-stack import-homepage">
          <a className="text-link" href={preview.homepage} target="_blank" rel="noopener noreferrer">Check repository homepage</a>
          <label className="checkbox-option">
            <input type="checkbox" checked={useHomepage} onChange={event => setUseHomepage(event.currentTarget.checked)} />
            Use the homepage as the live app URL
          </label>
        </div>
      )}
      <Link className={`button ${separate ? 'secondary' : 'primary'}`} to="/studio/apps/new" state={{
        importDraft: details, importSelection: preview.preview_id
          ? { preview_id: preview.preview_id, separate_import: separate } : undefined,
      }}>
        {separate ? 'Import as separate application' : 'Review draft'} <ArrowRight size={16} aria-hidden="true" />
      </Link>
    </section>
  )
}

export default function ImportApplication() {
  const { state } = useLocation()
  const navigate = useNavigate()
  const listingId = typeof state?.listingId === 'number' ? state.listingId : undefined
  const existingRepository = typeof state?.repository === 'string' ? state.repository : ''
  const title = listingId ? 'Check compatibility' : studioImport
  usePageTitle(title)
  const resultPanel = useRef<HTMLDivElement>(null)
  const [source, setSource] = useState<Source>(listingId && !existingRepository ? 'manifest' : 'github')
  const [profile, setProfile] = useState<ManifestProfile>('local')
  const [repository, setRepository] = useState(existingRepository)
  const [manifest, setManifest] = useState('')
  const [preview, setPreview] = useState<ImportPreview>()
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<unknown>()
  const [chosen, setChosen] = useState<number>()
  const candidate = preview?.source
  const pin: SourcePin | undefined = candidate?.manifest_digest && !candidate.build_issue
    ? { repository_url: candidate.repository_url, commit: candidate.commit, profile: candidate.profile } : undefined
  const existing = preview?.existing ?? []
  const linkable = preview?.linkable ?? []
  const updateId = listingId ?? chosen ?? (existing.length === 1 ? existing[0].id : undefined)

  useEffect(() => {
    if (preview) resultPanel.current?.focus()
  }, [preview])

  function resetPreview() {
    setPreview(undefined)
    setChosen(undefined)
    setError(undefined)
  }

  async function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0]
    if (!file) return
    resetPreview()
    if (file.size > manifestLimit) {
      setError(new Error('Choose a manifest no larger than 64 KiB.'))
      return
    }
    setReading(true)
    try {
      const content = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
      setManifest(content)
    } catch {
      setError(new Error('The file could not be read as UTF-8 YAML.'))
    } finally {
      setReading(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || reading) return
    resetPreview()
    if (source === 'manifest' && new TextEncoder().encode(manifest).length > manifestLimit) {
      setError(new Error('Use a manifest no larger than 64 KiB.'))
      return
    }
    setBusy(true)
    try {
      const result = source === 'github' ? await api.previewGitHubImport(repository, profile) : await api.inspectManifest(manifest, profile)
      setPreview(result)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  async function track() {
    if (!listingId || !pin || busy) return
    setBusy(true)
    setError(undefined)
    try {
      await api.trackPackage(listingId, pin)
      navigate(`/studio/apps/${listingId}`)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <BackLink to={listingId ? `/studio/apps/${listingId}` : '/studio'}>{listingId ? 'Back to listing' : 'Back to Studio'}</BackLink>
      <PageIntro title={title} description={listingId
        ? 'Check a repository manifest or upload the latest copy from your project.'
        : 'Preview metadata and check compatibility before saving a private Studio draft.'} />
      <div className="studio-import-columns">
        <form className="editor-panel import-form" onSubmit={submit}>
          <fieldset className="form-stack" disabled={busy || reading}>
            <fieldset className="platform-field">
              <legend>Import source</legend>
              <div className="checkbox-grid">
                <label className="checkbox-option">
                  <input name="source" type="radio" value="github" checked={source === 'github'} onChange={() => {
                    setSource('github')
                    resetPreview()
                  }} /> Public GitHub repository
                </label>
                <label className="checkbox-option">
                  <input name="source" type="radio" value="manifest" checked={source === 'manifest'} onChange={() => {
                    setSource('manifest')
                    resetPreview()
                  }} /> Local manifest
                </label>
              </div>
            </fieldset>
            {source === 'github' ? (
              <label className="field"><span>GitHub repository URL</span>
                <input type="url" autoCapitalize="none" spellCheck={false} required maxLength={250}
                  placeholder="https://github.com/owner/repository" value={repository} onChange={event => {
                    setRepository(event.currentTarget.value)
                    resetPreview()
                  }} />
              </label>
            ) : (
              <>
                <label className="field"><span>Choose manifest file</span>
                  <input type="file" accept=".yaml,.yml,text/yaml,application/yaml"
                    onClick={event => { event.currentTarget.value = '' }} onChange={event => void chooseFile(event)} />
                </label>
                <label className="field"><span>Manifest YAML</span>
                  <textarea rows={9} placeholder='spec_version: "0.1"' autoCapitalize="none" spellCheck={false}
                    value={manifest} required maxLength={manifestLimit} onChange={event => {
                      setManifest(event.currentTarget.value)
                      resetPreview()
                    }} />
                  <small>Paste YAML or load a UTF-8 file up to 64 KiB. Use this option for private or local projects.</small>
                </label>
              </>
            )}
            <label className="field"><span>Compatibility profile</span>
              <select value={profile} onChange={event => {
                setProfile(event.currentTarget.value as ManifestProfile)
                resetPreview()
              }}>
                {Object.entries(manifestProfiles).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <button className="button primary" type="submit" disabled={source === 'manifest' && !manifest.trim()}>
              <FileInput size={17} aria-hidden="true" />{source === 'github' ? 'Preview GitHub import' : 'Inspect manifest'}
            </button>
          </fieldset>
          {(busy || reading) && <Loading label={reading ? 'Reading manifest…' : source === 'github' ? 'Reading GitHub metadata…' : 'Checking manifest…'} />}
          <Notice error={error} />
        </form>
        <div className="studio-import-results">
          {preview && <div className="studio-import-results" ref={resultPanel} tabIndex={-1}>
            <CompatibilityPanel report={preview.report} source={candidate ?? undefined} repository={preview.repository ?? undefined} />
            {preview.notices.map(notice => <Notice key={notice}>{notice}</Notice>)}
            {listingId && pin && <button type="button" className="button secondary" disabled={busy}
              onClick={() => void track()}>{packageReview.track}</button>}
            {preview.preview_id && (listingId || existing.length > 0 || linkable.length > 0) && (
              <section className="editor-panel form-stack">
                <h2>{listingId ? 'Save this inspection' : existing.length ? 'Repository already in Studio' : 'Link an existing draft'}</h2>
                {!listingId && (existing.length > 1 || linkable.length > 0) && <label className="field">
                  <span>Studio listing</span>
                  <select value={updateId ?? ''} onChange={event => setChosen(Number(event.target.value) || undefined)}>
                    <option value="">Choose a listing</option>
                    {existing.map(app => <option key={app.id} value={app.id}>{app.name}</option>)}
                    {linkable.map(app => <option key={app.id} value={app.id}>{app.name} · Unlinked draft</option>)}
                  </select>
                </label>}
                {updateId && <ImportUpdate id={updateId} key={updateId} preview={preview}
                  linkRepository={linkable.some(app => app.id === updateId)} />}
              </section>
            )}
            {!listingId && <DraftPreview preview={preview} separate={existing.length > 0} />}
            {!listingId && <Link className="text-link" to="/studio">Cancel import</Link>}
          </div>}
          <IntegrationPrompt report={preview?.report} />
        </div>
      </div>
    </>
  )
}
