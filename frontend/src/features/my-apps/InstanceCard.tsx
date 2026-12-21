import { ArrowUpRight, MoreHorizontal, Pin, Play } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { InstanceCardData, RuntimeUsage } from '../../api/contracts'
import { Loading, Notice } from '../../components/Interface'
import { localInstallations, runtimeStates } from '../../copy'
import { ConnectionIcon } from './ConnectionIcon'
import { openApp } from './openApp'

type Panel = 'edit' | 'details' | 'advanced'
const stateDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

function uptime(seconds: number | null) {
  if (seconds === null) return '—'
  if (seconds < 60) return seconds + ' sec'
  if (seconds < 3600) return Math.floor(seconds / 60) + ' min'
  return Math.floor(seconds / 3600) + ' hr ' + Math.floor(seconds % 3600 / 60) + ' min'
}

export function launchAction(app: InstanceCardData) {
  if (app.runtime_type === 'external' || app.managed?.state === 'running') return 'open'
  if (app.managed?.state === 'stopped' || app.managed?.state === 'error') return 'start'
}

export function useInstanceActions(refresh: () => void) {
  const pending = useRef(false)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState<unknown>()
  const [fallback, setFallback] = useState('')

  async function change(label: string, action: () => Promise<unknown>, recheck = true) {
    if (pending.current) return
    pending.current = true
    setBusy(label)
    setError(undefined)
    if (recheck) setFallback('')
    try {
      await action()
    } catch (failure) {
      setError(failure)
    } finally {
      if (recheck) refresh()
      pending.current = false
      setBusy('')
    }
  }

  function launch(app: InstanceCardData) {
    const command = launchAction(app)
    if (command === 'open') void change('Opening…', async () => setFallback(await openApp(app.id)))
    if (command === 'start') void change('Starting…', () => api.lifecycle(app.id, 'start'))
  }

  return { change, launch, busy, error, fallback }
}

export function LaunchButton({ app, busy, launch, primary = false }: {
  app: InstanceCardData; busy: boolean; launch: () => void; primary?: boolean
}) {
  const action = launchAction(app)
  const label = action === 'start' ? 'Start' : 'Open'
  const Icon = action === 'start' ? Play : ArrowUpRight
  return <button className={`button ${primary ? 'primary' : 'secondary'}`} type="button" disabled={busy || !action}
    onClick={launch} aria-label={`${label} ${app.display_name}`}>
    {label} <Icon size={16} aria-hidden="true" />
  </button>
}

function UsageFacts({ usage }: { usage?: RuntimeUsage }) {
  if (!usage) return null
  return <dl className="runtime-usage">
    <div><dt>CPU</dt><dd>{usage.cpu_percent === null ? '—' : usage.cpu_percent.toFixed(1) + '%'}</dd></div>
    <div><dt>Memory</dt><dd>{usage.memory_bytes === null ? '—' : (usage.memory_bytes / 1048576).toFixed(1) + ' MiB'}</dd></div>
    <div><dt>Uptime</dt><dd>{uptime(usage.uptime_seconds)}</dd></div>
  </dl>
}

export function InstanceCard({ app, refresh, refreshing }: { app: InstanceCardData; refresh: () => void; refreshing: boolean }) {
  const actions = useInstanceActions(refresh)
  const menuButton = useRef<HTMLButtonElement>(null)
  const [menu, setMenu] = useState(false)
  const [panel, setPanel] = useState<Panel>()
  const [usage, setUsage] = useState<RuntimeUsage>()
  const managed = app.runtime_type === 'managed_container'
  const state = app.managed?.state ?? 'unavailable'
  const active = state === 'running' || state === 'unhealthy'
  const busy = !!actions.busy || refreshing
  const runtimeDisabled = busy || ['unavailable', 'installing', 'starting', 'removing'].includes(state)
  const changed = app.managed?.state_changed_at
  const pin = app.is_pinned ? 'Unpin' : 'Pin'
  const title = managed ? app.application_name || app.display_name : app.display_name
  const subtitle = title !== app.display_name ? app.display_name : app.location_label

  function closeMenu() {
    setMenu(false)
    menuButton.current?.focus()
  }

  function showPanel(next: Panel) {
    closeMenu()
    setPanel(current => current === next ? undefined : next)
  }

  function changeRuntime(label: string, action: () => Promise<unknown>) {
    closeMenu()
    setUsage(undefined)
    void actions.change(label, action)
  }

  function remove() {
    const confirmation = managed
      ? 'Remove this installation and keep its saved data?'
      : 'Remove this shortcut from My Apps? Your app can still be opened at its address.'
    if (window.confirm(confirmation)) changeRuntime('Removing…', () => api.removeConnection(app.id))
  }

  function rename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = String(new FormData(event.currentTarget).get('name') ?? '').trim()
    void actions.change('Saving…', async () => {
      await api.renameInstallation(app.id, name)
      setPanel(undefined)
    })
  }

  return (
    <article className="connection-card" id={`installation-${app.id}`} tabIndex={-1}>
      <div className="connection-header">
        <ConnectionIcon app={app} />
        <div className="connection-title"><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>
        <div className="connection-menu"
          onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setMenu(false) }}
          onKeyDown={event => {
            if (event.key === 'Escape' && menu) { event.preventDefault(); closeMenu() }
          }}>
          <button ref={menuButton} className="icon-button" type="button" aria-expanded={menu} disabled={!!actions.busy}
            aria-label={`Actions for ${app.display_name}`} onClick={() => setMenu(value => !value)}>
            <MoreHorizontal size={20} aria-hidden="true" />
          </button>
          {menu && <div className="connection-menu-items">
            {managed ? <>
              <button type="button" disabled={runtimeDisabled || !active} onClick={() =>
                changeRuntime('Restarting…', () => api.lifecycle(app.id, 'restart'))}>Restart</button>
              <button type="button" disabled={runtimeDisabled || !active} onClick={() =>
                changeRuntime('Stopping…', () => api.lifecycle(app.id, 'stop'))}>Stop</button>
              <button type="button" disabled={busy} onClick={() => showPanel('edit')}>Edit</button>
              <button type="button" onClick={() => showPanel('details')}>Instance details</button>
              <button type="button" onClick={() => showPanel('advanced')}>Advanced information</button>
              <button type="button" disabled={runtimeDisabled} onClick={() => {
                if (window.confirm('Recreate this container and reuse its saved data?')) {
                  changeRuntime('Recreating…', () => api.lifecycle(app.id, 'recreate'))
                }
              }}>Recreate container</button>
            </> : <Link to={`/my-apps/${app.id}/edit`}>Edit</Link>}
            <button className="remove-link" type="button" disabled={managed ? runtimeDisabled : busy} onClick={remove}>
              {managed ? 'Remove instance' : 'Remove from My Apps'}
            </button>
          </div>}
        </div>
      </div>
      {managed && <p className="runtime-state" data-state={state} role="status">{runtimeStates[state]}</p>}
      {actions.busy && <Loading label={actions.busy} />}
      <Notice error={actions.error} />
      {actions.fallback && <a className="text-link" href={actions.fallback} target="_blank" rel="noopener noreferrer">Continue to app</a>}
      <div className="connection-actions">
        <LaunchButton app={app} busy={busy} launch={() => actions.launch(app)} />
        <button className="icon-button" type="button" disabled={busy} aria-pressed={app.is_pinned}
          onClick={() => void actions.change('Saving…', () => api.pinConnection(app.id, !app.is_pinned))}
          aria-label={`${pin} ${app.display_name}`} title={pin}>
          <Pin size={17} fill={app.is_pinned ? 'currentColor' : 'none'} aria-hidden="true" />
        </button>
      </div>
      {panel === 'edit' && <form className="connection-options form-stack" aria-label="Edit instance name" onSubmit={rename}>
        <label className="field"><span>Instance name</span>
          <input name="name" required maxLength={90} defaultValue={app.display_name} disabled={busy} />
        </label>
        <div className="button-row">
          <button className="button secondary compact" type="submit" disabled={busy}>Save name</button>
          <button className="text-link" type="button" onClick={() => setPanel(undefined)}>Cancel</button>
        </div>
      </form>}
      {panel === 'details' && <section className="connection-options form-stack" aria-label="Instance details">
        <strong>Instance details</strong>
        {app.installed_version && <p className="connection-hint">Version {app.installed_version}</p>}
        {changed && <p className="connection-hint">Last state change <time dateTime={changed}>{stateDate.format(new Date(changed))}</time></p>}
        {app.managed?.error && <p className="connection-hint">{app.managed.error}</p>}
        <button className="text-link" type="button" disabled={busy} onClick={refresh}>{localInstallations.refresh}</button>
      </section>}
      {panel === 'advanced' && <section className="connection-options form-stack" aria-label="Advanced information">
        <strong>Advanced information</strong>
        <button className="text-link" type="button" disabled={runtimeDisabled || state !== 'running'}
          onClick={() => void actions.change('Measuring resource usage…', async () => setUsage(await api.runtimeUsage(app.id)), false)}>
          Measure resource usage
        </button>
        <UsageFacts usage={usage} />
      </section>}
    </article>
  )
}
