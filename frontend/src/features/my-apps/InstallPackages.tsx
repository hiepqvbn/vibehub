import { Compass, Download, Layers, Link2, Package } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { ApprovedPackage, InstallInput, InstallListing, InstallTarget, InstanceDetail, RuntimeState } from '../../api/contracts'
import { BackLink, EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { localInstallations, runtimeStates } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { AppIcon } from '../catalog/AppCard'
import { ConnectionIcon } from './ConnectionIcon'
import { LaunchButton, useInstanceActions } from './InstanceCard'

export function useInstallOptions(target?: InstallTarget, enabled = true) {
  const { slug, listingId } = target ?? {}
  const load = useCallback((signal: AbortSignal) => {
    if (!enabled) return Promise.resolve(undefined)
    return api.installOptions(signal, slug ? { slug } : listingId !== undefined ? { listingId } : undefined)
  }, [enabled, slug, listingId])
  return useResource(load)
}

const installingStates: RuntimeState[] = ['installing', 'starting', 'checking_readiness']

function InstallForm({ app, listing, cancel }: {
  app: ApprovedPackage; listing?: InstallListing | null; cancel: () => void
}) {
  const request = useRef<InstallInput>(undefined)
  const pending = useRef(false)
  const [busy, setBusy] = useState(false)
  const [following, setFollowing] = useState(false)
  const [instance, setInstance] = useState<InstanceDetail>()
  const [phase, setPhase] = useState('Preparing')
  const [error, setError] = useState<unknown>()
  const actions = useInstanceActions(() => {})
  const name = listing?.name ?? app.name
  const working = busy || following

  useEffect(() => {
    const key = request.current?.install_key
    if (!working || !key) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    const deadline = Date.now() + 120_000
    async function observe(installKey: string) {
      try {
        const current = await api.installStatus(installKey, controller.signal)
        if (controller.signal.aborted) return
        const state = current.managed?.state
        if (state && installingStates.includes(state)) setPhase(runtimeStates[state])
        else if (following) {
          setInstance(current)
          setFollowing(false)
          return
        }
      } catch {
        // The reservation may not exist yet. The install request also returns the final result.
      }
      if (controller.signal.aborted) return
      if (following && Date.now() > deadline) {
        setError(new Error('The installation status could not be confirmed. Check My Apps or retry this installation.'))
        setFollowing(false)
      } else {
        timer = setTimeout(() => void observe(installKey), 800)
      }
    }
    timer = setTimeout(() => void observe(key), 350)
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [working, following])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current) return
    const fields = new FormData(event.currentTarget)
    pending.current = true
    setBusy(true)
    setError(undefined)
    setPhase(instance ? 'Starting' : 'Preparing')
    try {
      request.current ??= {
        install_key: crypto.randomUUID(), package_id: app.id, application_id: listing?.id,
        display_name: String(fields.get('instanceName') ?? '').trim() || null,
      }
      const result = instance ? await api.lifecycle(instance.id, 'start') : await api.install(request.current)
      setInstance(result)
      const state = result.managed?.state
      if (state && installingStates.includes(state)) {
        setPhase(runtimeStates[state])
        setFollowing(true)
      }
    } catch (failure) {
      setError(failure)
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  if (instance?.managed?.state === 'running') return (
    <div className="form-stack" aria-label="Installation complete">
      <p role="status" className="runtime-state" data-state="running">Running · {instance.display_name}</p>
      <div className="button-row">
        <LaunchButton app={instance} busy={!!actions.busy} launch={() => actions.launch(instance)} primary />
        <Link className="button secondary" to={`/my-apps#installation-${instance.id}`}>Go to My Apps</Link>
      </div>
      <Notice error={actions.error} />
      {actions.fallback && <a className="text-link" href={actions.fallback} target="_blank" rel="noopener noreferrer">Continue to app</a>}
    </div>
  )

  const failure = !working && (error || instance && new Error(
    instance.managed?.error ?? 'The app did not become ready. Retry this installation.',
  ))
  return (
    <form className="form-stack runtime-install-form" onSubmit={submit} aria-label={'Install ' + name}>
      <label className="field">
        <span>Instance name (optional)</span>
        <input name="instanceName" maxLength={90} placeholder={name} disabled={working || !!request.current} />
      </label>
      <dl className="import-facts">
        <div><dt>Hosting</dt><dd>This Mac</dd></div>
        <div><dt>Storage</dt><dd>{app.storage_count === 0
          ? 'This package declares no persistent storage.' : 'This copy keeps its data in separate storage on this Mac.'}</dd></div>
      </dl>
      {app.authentication === 'none' && <p className="connection-hint">{localInstallations.noLogin}</p>}
      <details className="detail-disclosure">
        <summary>Permissions</summary>
        <p className="disclosure-content">Browser access stays on this Mac. The app runs on an isolated network and has access to its own declared storage.</p>
      </details>
      {Boolean(failure) && <Notice error={failure} />}
      {!working && instance && <Link className="text-link" to={`/my-apps#installation-${instance.id}`}>Manage in My Apps</Link>}
      {working && <Loading label={phase + '…'} />}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={working}>
          {failure ? 'Retry installation' : localInstallations.install}
        </button>
        <button type="button" className="button secondary" onClick={cancel} disabled={working}>Cancel</button>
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
  const listing = options.data?.application
  const targeted = !!(slug || listingId)
  const available = packages.filter(pkg => pkg.available)
  const direct = targeted && available.length === 1 ? available[0].id : undefined
  const back = listingId ? `/studio/apps/${listingId}` : slug ? `/apps/${slug}` : '/my-apps'
  const title = targeted ? 'Install on this Mac' : localInstallations.title
  usePageTitle(title)

  return (
    <div className="container page">
      <BackLink to={back}>{listingId ? 'Back to Studio listing' : slug ? 'Back to Explore listing' : 'Back to My Apps'}</BackLink>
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
              {listing ? <AppIcon app={listing} /> : <ConnectionIcon app={{
                display_name: app.name, icon: 'box', color: 'indigo', catalog_icon: null, catalog_icon_url: null,
              }} />}
              <div className="connection-title"><h3>{listing?.name ?? app.name}</h3><p>Package version {app.version}</p></div>
            </div>
            {!app.available ? <p className="connection-hint">{app.reason}</p> : (selected ?? direct) === app.id ? (
              <InstallForm app={app} listing={listing} cancel={() => direct ? navigate(back) : setSelected(undefined)} />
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
      {targeted && <p className="install-alternative"><Link className="text-link" to="/my-apps/install">{localInstallations.title}</Link></p>}
    </div>
  )
}

export function InstallFromStudio() {
  usePageTitle('Install from Studio')
  const options = useInstallOptions()
  const apps = useResource(api.managedApps)
  const available = new Set(options.data?.installable_applications)
  const matching = apps.data?.filter(app => available.has(app.id)) ?? []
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
