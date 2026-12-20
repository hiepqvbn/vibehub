import { Download } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { api } from '../../api/client'
import type { ApprovedPackage } from '../../api/contracts'
import { Loading, Notice } from '../../components/Interface'
import { localInstallations } from '../../copy'
import { useResource } from '../../utils/resources'
import { ConnectionIcon } from './ConnectionIcon'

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

export function InstallPackages({ onInstalled, catalogSlug }: { onInstalled: () => void; catalogSlug?: string }) {
  const options = useResource(api.installOptions)
  const [selected, setSelected] = useState<string>()
  const packages = options.data?.packages.filter(app => !catalogSlug || app.catalog_slug === catalogSlug) ?? []
  if (!options.data?.enabled || (catalogSlug && !packages.length)) return null

  return (
    <section className="connection-section runtime-packages" aria-label={localInstallations.title}>
      <div className="section-heading runtime-heading">
        <h2><Download size={18} aria-hidden="true" /> {localInstallations.title}</h2>
        {!catalogSlug && <button className="text-link" type="button" onClick={options.retry} disabled={options.loading}>
          {localInstallations.refresh}
        </button>}
      </div>
      <Notice error={options.error}>{options.data.reason}</Notice>
      {options.loading && <Loading label="Checking local packages…" />}
      {packages.length === 0 && !options.data.reason && !options.loading &&
        <p className="connection-hint">Approve a local package on this Mac to install it here.</p>}
      <div className="connection-grid">
        {packages.map(app => (
          <article className="connection-card" key={app.id}>
            <div className="connection-header">
              <ConnectionIcon app={{
                display_name: app.name, icon: 'box', color: 'indigo', catalog_icon: null, catalog_icon_url: null,
              }} />
              <div className="connection-title"><h3>{app.name}</h3><p>Version {app.version}</p></div>
            </div>
            {!app.available ? <p className="connection-hint">{app.reason}</p> : selected === app.id ? (
              <InstallForm app={app} cancel={() => setSelected(undefined)} onInstalled={() => {
                setSelected(undefined)
                onInstalled()
              }} />
            ) : (
              <div className="connection-actions">
                <button type="button" className="button secondary" disabled={selected !== undefined || options.loading}
                  aria-label={'Install ' + app.name} onClick={() => setSelected(app.id)}>
                  {localInstallations.install}
                </button>
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}
