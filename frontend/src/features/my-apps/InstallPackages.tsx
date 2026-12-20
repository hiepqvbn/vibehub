import { Compass, Download, Layers, Link2, Package } from 'lucide-react'
import { useCallback, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { ApprovedPackage, InstallTarget } from '../../api/contracts'
import { BackLink, EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { localInstallations } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { AppIcon } from '../catalog/AppCard'
import { ConnectionIcon } from './ConnectionIcon'

export function useInstallOptions(target?: InstallTarget, enabled = true) {
  const { slug, listingId } = target ?? {}
  const load = useCallback((signal: AbortSignal) => {
    if (!enabled) return Promise.resolve(undefined)
    return api.installOptions(signal, slug ? { slug } : listingId !== undefined ? { listingId } : undefined)
  }, [enabled, slug, listingId])
  return useResource(load)
}

function InstallForm({ app, onInstalled, cancel }: {
  app: ApprovedPackage; onInstalled: () => void; cancel: () => void
}) {
  const identity = useRef<string>(undefined)
  const pending = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current) return
    const fields = new FormData(event.currentTarget)
    pending.current = true
    setBusy(true)
    setError(undefined)
    try {
      identity.current ??= crypto.randomUUID()
      await api.install({
        install_key: identity.current, package_id: app.id,
        display_name: String(fields.get('instanceName') ?? '').trim() || null,
      })
      onInstalled()
    } catch (failure) {
      setError(failure)
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  return (
    <form className="form-stack runtime-install-form" onSubmit={submit} aria-label={'Install ' + app.name}>
      <label className="field">
        <span>Instance name (optional)</span>
        <input name="instanceName" maxLength={90} placeholder={app.name} disabled={busy} />
      </label>
      {app.authentication === 'none' && <p className="connection-hint">{localInstallations.noLogin}</p>}
      <Notice error={error} />
      {busy && <Loading label={'Installing ' + app.name + '…'} />}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={busy}>{localInstallations.install}</button>
        <button type="button" className="button secondary" onClick={cancel} disabled={busy}>Cancel</button>
      </div>
    </form>
  )
}

export function InstallPage() {
  const { slug, listingId } = useParams()
  const navigate = useNavigate()
  const options = useInstallOptions(listingId ? { listingId: Number(listingId) } : slug ? { slug } : undefined)
  const [selected, setSelected] = useState<string>()
  const packages = options.data?.packages ?? []
  const title = slug || listingId ? 'Install on this Mac' : localInstallations.title
  usePageTitle(title)

  return (
    <div className="container page">
      <BackLink to={listingId ? '/studio' : '/my-apps'}>{listingId ? 'Back to Studio' : 'Back to My Apps'}</BackLink>
      <PageIntro title={title}>
        <button className="button secondary" type="button" onClick={options.retry} disabled={options.loading || !!selected}>
          {localInstallations.refresh}
        </button>
      </PageIntro>
      {options.error && <ErrorState error={options.error} retry={options.retry} />}
      {options.loading && <Loading label="Checking local packages…" />}
      {options.data?.reason && <Notice>{options.data.reason}</Notice>}
      {!packages.length && !options.data?.reason && options.data && <EmptyState icon={Package} title="No matching approved packages"
        description="Approved local packages will appear here when available." />}
      {packages.length > 0 && <section aria-label={localInstallations.title} className="connection-grid">
        {packages.map(app => (
          <article className="connection-card" key={app.id}>
            <div className="connection-header">
              <ConnectionIcon app={{
                display_name: app.name, icon: 'box', color: 'indigo', catalog_icon: null, catalog_icon_url: null,
              }} />
              <div className="connection-title"><h3>{app.name}</h3><p>Version {app.version}</p></div>
            </div>
            {!app.available ? <p className="connection-hint">{app.reason}</p> : selected === app.id ? (
              <InstallForm app={app} cancel={() => setSelected(undefined)} onInstalled={() => navigate('/my-apps')} />
            ) : (
              <div className="connection-actions">
                <button type="button" className="button secondary" disabled={selected !== undefined || options.loading}
                  aria-label={'Install ' + app.name} onClick={() => setSelected(app.id)}>
                  <Download size={16} aria-hidden="true" />{localInstallations.install}
                </button>
              </div>
            )}
          </article>
        ))}
      </section>}
      {(slug || listingId) && <p className="install-alternative"><Link className="text-link" to="/my-apps/install">{localInstallations.title}</Link></p>}
    </div>
  )
}

export function InstallFromStudio() {
  usePageTitle('Install from Studio')
  const options = useInstallOptions()
  const apps = useResource(api.managedApps)
  const availableSlugs = new Set(options.data?.packages.filter(pkg => pkg.available).map(pkg => pkg.catalog_slug))
  const matching = apps.data?.filter(app => availableSlugs.has(app.slug)) ?? []
  return (
    <div className="container page">
      <BackLink to="/my-apps/add">Back to Add App</BackLink>
      <PageIntro title="Install from Studio" description="Choose one of your listings with an approved local package.">
        <Link className="button secondary" to="/my-apps/install">{localInstallations.title}</Link>
      </PageIntro>
      {(options.loading || apps.loading) && <Loading label="Checking your apps…" />}
      {options.error && <ErrorState error={options.error} retry={options.retry} />}
      {apps.error && <ErrorState error={apps.error} retry={apps.retry} />}
      {options.data?.reason && <Notice>{options.data.reason}</Notice>}
      {matching.length > 0 ? <ul className="listing-list">
        {matching.map(app => (
          <li className="admin-row" key={app.id}>
            <AppIcon app={app} />
            <div className="listing-label"><strong>{app.name}</strong></div>
            <Link className="button primary compact" to={`/my-apps/install/studio/${app.id}`} aria-label={`Install ${app.name}`}>Install</Link>
          </li>
        ))}
      </ul> : options.data?.enabled && !options.data.reason && apps.data && <EmptyState icon={Layers}
        title="No matching Studio listings" description="Available packages includes approvals that have no matching Studio listing." />}
    </div>
  )
}

const addChoices = [
  { to: '/explore', label: 'Browse applications', description: 'Find useful apps in Explore.', icon: Compass },
  { to: '/my-apps/install-from-studio', label: 'Install from Studio', description: 'Install a compatible app you created.', icon: Layers },
  { to: '/my-apps/new', label: 'Add shortcut', description: 'Connect an app using its address.', icon: Link2 },
]

export function AddApp() {
  usePageTitle('Add App')
  return (
    <div className="container page">
      <BackLink to="/my-apps">Back to My Apps</BackLink>
      <PageIntro title="Add App" />
      <div className="connection-grid add-choices">
        {addChoices.map(({ to, label, description, icon: Icon }) => (
          <Link className="connection-card add-choice" key={to} to={to}>
            <span className="choice-icon"><Icon size={23} aria-hidden="true" /></span>
            <strong>{label}</strong>
            <span>{description}</span>
          </Link>
        ))}
      </div>
    </div>
  )
}
