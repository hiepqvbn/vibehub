import { Search } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { AppCardData, AppDetailData, InstanceColor, InstanceDetail, InstanceIcon } from '../../api/contracts'
import { BackLink, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { connectionColors, connectionIcons } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { AppIcon } from '../catalog/AppCard'
import { ConnectionIcon } from './ConnectionIcon'

function CatalogPicker({ select }: { select: (app: AppCardData) => Promise<void> }) {
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>()
  const search = useCallback((signal: AbortSignal) => api.apps(new URLSearchParams({
    q: query, size: '8',
  }), signal), [query])
  const results = useResource(search)

  return (
    <div className="connection-picker form-stack">
      <label className="field">
        <span>Search the catalog</span>
        <input type="search" maxLength={160} value={query} onChange={event => setQuery(event.target.value)} />
      </label>
      <Notice error={error} />
      {results.loading && <Loading label="Finding catalog apps…" />}
      {results.error && <ErrorState error={results.error} retry={results.retry} />}
      {results.data && (results.data.items.length ? <ul className="picker-results">
        {results.data.items.map(app => <li key={app.slug}>
          <button type="button" className="picker-app" disabled={pending} onClick={async () => {
            setPending(true)
            setError(undefined)
            try {
              await select(app)
            } catch (failure) {
              setError(failure)
              setPending(false)
            }
          }}><AppIcon app={app} /> <span>{app.name}</span></button>
        </li>)}
      </ul> : <p>No published apps match this search.</p>)}
    </div>
  )
}

function hostFor(raw: string) {
  try { return new URL(raw).hostname.toLowerCase().replace(/\.$/, '') } catch { return '' }
}

function ConnectionForm({ instance, catalog }: { instance?: InstanceDetail; catalog?: AppDetailData }) {
  const navigate = useNavigate()
  const [selected, setSelected] = useState(catalog)
  const [slug, setSlug] = useState(instance?.application_slug ?? catalog?.slug ?? null)
  const [name, setName] = useState(instance?.display_name ?? catalog?.name ?? '')
  const [url, setUrl] = useState(instance?.launch_url ?? '')
  const [description, setDescription] = useState(instance?.description ?? catalog?.short_description ?? '')
  const [icon, setIcon] = useState<InstanceIcon>(instance?.icon ?? (catalog ? 'catalog' : 'initials'))
  const [color, setColor] = useState<InstanceColor>(instance?.color ?? 'indigo')
  const [choosing, setChoosing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const host = hostFor(url)
  const loopback = host === 'localhost' || host.endsWith('.localhost') || host.startsWith('127.') || host === '[::1]'
  const sharedHost = host && host === window.location.hostname.toLowerCase().replace(/\.$/, '')

  async function pick(app: AppCardData) {
    const detail = await api.app(app.slug)
    setSelected(detail)
    setSlug(detail.slug)
    setName(current => current || detail.name)
    setDescription(current => current || detail.short_description)
    setIcon(current => current === 'initials' ? 'catalog' : current)
    setChoosing(false)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const payload = {
      display_name: name, launch_url: url, description: description.trim() || null, application_slug: slug,
      location_label: String(fields.get('location') ?? '').trim() || null,
      installed_version: String(fields.get('version') ?? '').trim() || null, icon, color,
    }
    setBusy(true)
    setError(undefined)
    try {
      if (instance) await api.updateConnection(instance.id, payload)
      else await api.connectApp(payload)
      navigate('/my-apps', { replace: true })
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className="editor-panel connection-form form-stack" onSubmit={save}>
      <div className="connection-form-heading">
        <ConnectionIcon app={{
          display_name: name, icon, color, catalog_icon_url: selected?.icon_url ?? instance?.catalog_icon_url ?? null,
          catalog_icon: selected?.category.icon ?? instance?.catalog_icon ?? null,
        }} />
        <div><h2>Connect an existing app</h2><p>Save a shortcut to an app that already runs.</p></div>
      </div>
      {slug && <div className="connection-linked">
        <span>Catalog listing · {selected?.name ?? slug}</span>
        <button type="button" className="text-link" onClick={() => {
          setSlug(null)
          setSelected(undefined)
          if (icon === 'catalog') setIcon('initials')
        }}>Unlink</button>
      </div>}
      {!instance && !slug && <button className="text-link" type="button" aria-expanded={choosing}
        onClick={() => setChoosing(value => !value)}><Search size={16} aria-hidden="true" /> Choose from catalog</button>}
      {choosing && <CatalogPicker select={pick} />}
      <label className="field"><span>App name</span>
        <input required maxLength={90} value={name} onChange={event => setName(event.target.value)} />
      </label>
      <label className="field"><span>App URL</span>
        <input type="url" required inputMode="url" autoCapitalize="none" spellCheck={false} maxLength={2048}
          placeholder="http://192.168.1.20:8080" value={url} onChange={event => setUrl(event.target.value)} />
      </label>
      <p className="connection-hint">Paste the address you use to open the app. Keep passwords and access tokens out of the URL.</p>
      {selected?.links.live && <div className="connection-linked">
        <p>Use the catalog’s public website to open the existing external service.</p>
        <button type="button" className="text-link" onClick={() => setUrl(selected?.links.live ?? '')}>Use public website</button>
      </div>}
      {loopback && <Notice>Localhost and loopback addresses refer to the device opening the link.</Notice>}
      {sharedHost && <Notice>Use different hostnames for this app and VibeHub when opening the shortcut. Browsers can share cookies across ports on the same hostname.</Notice>}
      <details className="connection-options">
        <summary>Icon and optional details</summary>
        <div className="form-stack">
          {instance && !slug && <button className="text-link" type="button" aria-expanded={choosing}
            onClick={() => setChoosing(value => !value)}>Choose from catalog</button>}
          <div className="fields-two">
            <label className="field"><span>Icon</span>
              <select value={icon} onChange={event => setIcon(event.target.value as InstanceIcon)}>
                {Object.entries(connectionIcons).filter(([key]) => key !== 'catalog' || slug).map(([key, label]) => (
                  <option value={key} key={key}>{label}</option>
                ))}
              </select>
            </label>
            <label className="field"><span>Color</span>
              <select value={color} onChange={event => setColor(event.target.value as InstanceColor)}>
                {Object.entries(connectionColors).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
              </select>
            </label>
          </div>
          <label className="field"><span>Description</span>
            <textarea maxLength={240} rows={2} value={description} onChange={event => setDescription(event.target.value)} />
          </label>
          <div className="fields-two">
            <label className="field"><span>Location</span><input name="location" maxLength={80} defaultValue={instance?.location_label ?? ''} /></label>
            <label className="field"><span>Installed version</span><input name="version" maxLength={40} defaultValue={instance?.installed_version ?? ''} /></label>
          </div>
        </div>
      </details>
      <Notice error={error} />
      <div className="button-row">
        <button className="button primary" type="submit" disabled={busy}>{instance ? 'Save changes' : 'Add App'}</button>
        <Link className="button secondary" to="/my-apps">Cancel</Link>
      </div>
    </form>
  )
}

function CatalogConnection({ slug }: { slug: string }) {
  const load = useCallback((signal: AbortSignal) => api.app(slug, signal), [slug])
  const result = useResource(load)
  if (result.error) return <>
    <ErrorState error={result.error} retry={result.retry} />
    <Link className="text-link" to="/my-apps/new">Enter an app manually</Link>
  </>
  return result.data ? <ConnectionForm key={slug} catalog={result.data} /> : <Loading />
}

function EditConnection({ id }: { id: string }) {
  const load = useCallback((signal: AbortSignal) => api.myApp(id, signal), [id])
  const result = useResource(load)
  if (result.error) return <ErrorState error={result.error} retry={result.retry} />
  if (result.data?.runtime_type === 'managed_container') return <Notice>Use the controls in My Apps for this installation.</Notice>
  return result.data ? <ConnectionForm key={id} instance={result.data} /> : <Loading />
}

export function ConnectionEditor() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const slug = params.get('catalog')
  const title = id ? 'Edit app' : 'Add App'
  usePageTitle(title)
  return (
    <div className="container page">
      <BackLink to="/my-apps">My Apps</BackLink>
      <PageIntro title={title} />
      {id ? <EditConnection id={id} /> : slug ? <CatalogConnection slug={slug} /> : <ConnectionForm />}
    </div>
  )
}
