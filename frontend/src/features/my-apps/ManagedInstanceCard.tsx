import { ArrowUpRight } from 'lucide-react'
import { useRef, useState } from 'react'
import { api } from '../../api/client'
import type { InstanceCardData, RuntimeUsage } from '../../api/contracts'
import { Loading, Notice } from '../../components/Interface'
import { localInstallations, runtimeStates } from '../../copy'
import { ConnectionIcon } from './ConnectionIcon'
import { openApp } from './openApp'

const stateDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

function uptime(seconds: number | null) {
  if (seconds === null) return '—'
  if (seconds < 60) return seconds + ' sec'
  if (seconds < 3600) return Math.floor(seconds / 60) + ' min'
  return Math.floor(seconds / 3600) + ' hr ' + Math.floor(seconds % 3600 / 60) + ' min'
}

export function ManagedInstanceCard({ app, refresh, refreshing }: {
  app: InstanceCardData; refresh: () => void; refreshing: boolean
}) {
  const pending = useRef(false)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState<unknown>()
  const [fallback, setFallback] = useState('')
  const [usage, setUsage] = useState<RuntimeUsage>()
  const state = app.managed?.state ?? 'unavailable'
  const active = state === 'running' || state === 'unhealthy'
  const transition = state === 'installing' || state === 'starting' || state === 'removing'
  const disabled = !!busy || refreshing || transition || state === 'unavailable'
  const changed = app.managed?.state_changed_at

  async function change(label: string, action: () => Promise<unknown>, recheck = true) {
    if (pending.current) return
    pending.current = true
    setBusy(label)
    setError(undefined)
    if (recheck) {
      setUsage(undefined)
      setFallback('')
    }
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

  return (
    <article className="connection-card">
      <div className="connection-header">
        <ConnectionIcon app={app} />
        <div className="connection-title"><h3>{app.display_name}</h3><p>Version {app.installed_version}</p></div>
      </div>
      <p className="runtime-state" data-state={state} role="status">{runtimeStates[state]}</p>
      {busy && <Loading label={busy} />}
      <Notice error={error}>{app.managed?.error}</Notice>
      {fallback && state === 'running' && <a className="text-link" href={fallback} target="_blank" rel="noopener noreferrer">
        Continue to app
      </a>}
      <div className="connection-actions runtime-actions">
        <button className="button secondary" disabled={disabled || state !== 'running'}
          aria-label={'Open ' + app.display_name} onClick={() => void change('Opening…', async () => {
            const url = await openApp(app.id)
            setFallback(url)
          })}>
          Open <ArrowUpRight size={16} aria-hidden="true" />
        </button>
        <button className="button secondary" disabled={disabled} onClick={() => void change(
          active ? 'Stopping…' : 'Starting…', () => api.lifecycle(app.id, active ? 'stop' : 'start'),
        )}>{active ? 'Stop' : 'Start'}</button>
        <button className="button secondary" disabled={disabled || !active}
          onClick={() => void change('Restarting…', () => api.lifecycle(app.id, 'restart'))}>Restart</button>
      </div>
      <details className="connection-options">
        <summary>Instance details</summary>
        <div className="form-stack">
          {changed && <p className="connection-hint">Last state change <time dateTime={changed}>
            {stateDate.format(new Date(changed))}
          </time></p>}
          <button className="text-link" type="button" disabled={!!busy || refreshing} onClick={refresh}>
            {localInstallations.refresh}
          </button>
          <details className="connection-options">
            <summary>Advanced</summary>
            <div className="form-stack">
              <button className="text-link" type="button" disabled={disabled || state !== 'running'}
                onClick={() => void change('Measuring resource usage…', async () => {
                  setUsage(await api.runtimeUsage(app.id))
                }, false)}>Measure resource usage</button>
              {usage && <dl className="runtime-usage">
                <div><dt>CPU</dt><dd>{usage.cpu_percent === null ? '—' : usage.cpu_percent.toFixed(1) + '%'}</dd></div>
                <div><dt>Memory</dt><dd>{usage.memory_bytes === null ? '—' : (usage.memory_bytes / 1048576).toFixed(1) + ' MiB'}</dd></div>
                <div><dt>Uptime</dt><dd>{uptime(usage.uptime_seconds)}</dd></div>
              </dl>}
              <button className="text-link" type="button" disabled={disabled} onClick={() => {
                if (window.confirm('Recreate this container and reuse its saved data?')) {
                  void change('Recreating…', () => api.lifecycle(app.id, 'recreate'))
                }
              }}>Recreate container</button>
            </div>
          </details>
          <button className="text-link runtime-remove" type="button" disabled={disabled} onClick={() => {
            if (window.confirm('Remove this installation and keep its saved data?')) {
              void change('Removing…', () => api.removeConnection(app.id))
            }
          }}>Remove instance</button>
        </div>
      </details>
    </article>
  )
}
