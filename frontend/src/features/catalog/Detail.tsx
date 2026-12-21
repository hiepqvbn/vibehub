import {
  ArrowRight, Check, ChevronDown, CodeXml, Download, ExternalLink, Globe, ImageOff,
  Link2, Server, ShieldCheck,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ApiError, api } from '../../api/client'
import type { AppCardData, ListingData, Screenshot } from '../../api/contracts'
import { BackLink, EmptyState, ErrorState, Loading, Notice } from '../../components/Interface'
import { localInstallations, methods, platforms, runtimeStates } from '../../copy'
import { dateLabel, usePageTitle, useResource } from '../../utils/resources'
import { useAuth } from '../auth/AuthContext'
import { useInstallOptions } from '../my-apps/InstallPackages'
import { LaunchButton, launchAction, useInstanceActions } from '../my-apps/InstanceCard'
import { AppGrid, AppIcon, SaveButton, methodIcons } from './AppCard'

function ShareButton({ slug }: { slug: string }) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'manual'>('idle')
  const url = new URL(`/apps/${slug}`, window.location.origin).href
  async function copy() {
    try {
      await navigator.clipboard.writeText(url)
      setStatus('copied')
    } catch {
      setStatus('manual')
    }
  }
  return (
    <div className="share-control">
      <button className="button secondary" type="button" onClick={copy}>
        {status === 'copied' ? <Check size={17} aria-hidden="true" /> : <Link2 size={17} aria-hidden="true" />}
        <span aria-live="polite">{status === 'copied' ? 'Link copied' : 'Copy share link'}</span>
      </button>
      {status === 'manual' && (
        <input
          className="share-fallback" aria-label="Select and copy this link" value={url} readOnly
          ref={element => { element?.focus(); element?.select() }}
        />
      )}
    </div>
  )
}

function ScreenshotFrame({ screenshot }: { screenshot: Screenshot }) {
  const [failed, setFailed] = useState(false)
  return (
    <figure>
      <a className="screenshot-frame" href={screenshot.url} target="_blank" rel="noopener noreferrer" aria-label={`Open image of ${screenshot.alt}`}>
        {failed ? <span className="image-fallback"><ImageOff size={22} aria-hidden="true" /> Image unavailable</span> : (
          <img src={screenshot.url} alt={screenshot.alt} loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
        )}
      </a>
      <figcaption>{screenshot.alt}</figcaption>
    </figure>
  )
}

export function ListingView({ app, preview = false, titleHidden = false, related = [] }: {
  app: ListingData; preview?: boolean; titleHidden?: boolean; related?: AppCardData[]
}) {
  const installation = useRef<HTMLDetailsElement>(null)
  const { hash } = useLocation()
  const { account } = useAuth()
  const selfHost = app.methods.includes('self_host')
  const options = useInstallOptions({ slug: app.slug }, !preview && !!account)
  const [chosen, setChosen] = useState<number>()
  const copies = options.data?.instances ?? []
  const installed = copies.find(instance => instance.id === chosen)
    ?? copies.find(instance => launchAction(instance) === 'open')
    ?? copies.find(instance => launchAction(instance) === 'start') ?? copies[0]
  const installable = options.data?.packages.some(item => item.available)
  const managedPrimary = Boolean(installable || (installed && launchAction(installed)))
  const actions = useInstanceActions(options.retry)
  const hasManaged = app.methods.includes('managed') || !!options.data?.packages.length
  const hostingHint = hasManaged && !installable
    ? options.data?.enabled ? 'Managed installation is temporarily unavailable on this Mac.'
      : 'Managed installation is available to the local operator on this Mac.'
    : null
  useEffect(() => {
    if (hash === '#installation' && installation.current) {
      installation.current.open = true
      installation.current.scrollIntoView({ block: 'start' })
    }
  }, [hash])

  return (
    <>
      <section className="detail-hero">
        <div className="detail-identity">
          <AppIcon app={app} large />
          <div>
            {app.category && <Link className="detail-category" to={`/explore?category=${app.category.slug}`}>{app.category.name}</Link>}
            {!titleHidden && <h1>{app.name}</h1>}
            {app.short_description && <p>{app.short_description}</p>}
            <div className="detail-creator">By {app.creator}</div>
          </div>
        </div>
        <div className="detail-actions">
          {copies.length > 1 && <label className="field installation-picker"><span>Your installation</span>
            <select value={installed?.id} onChange={event => setChosen(Number(event.target.value))}>
              {copies.map(copy => <option key={copy.id} value={copy.id}>{copy.display_name} · {runtimeStates[copy.managed?.state ?? 'unavailable']}</option>)}
            </select>
          </label>}
          {installed && launchAction(installed) && <LaunchButton app={installed} busy={!!actions.busy || options.loading}
            primary launch={() => actions.launch(installed)} />}
          {installable && <Link className={`button ${installed && launchAction(installed) ? 'secondary' : 'primary'}`} to={`/my-apps/install/${app.slug}`}>
            <Download size={17} aria-hidden="true" />
            {installed || !!options.data?.instances.length ? localInstallations.installAnother : localInstallations.install}
          </Link>}
          {app.methods.includes('browser') && app.links.live && (
            <a className={`button ${managedPrimary ? 'secondary' : 'primary'}`} href={app.links.live} target="_blank" rel="noopener noreferrer">
              <Globe size={17} aria-hidden="true" /> Open app <ExternalLink size={14} aria-hidden="true" />
            </a>
          )}
          {app.methods.includes('download') && app.links.download && (
            <a className={`button ${managedPrimary || app.methods.includes('browser') ? 'secondary' : 'primary'}`} href={app.links.download} target="_blank" rel="noopener noreferrer">
              <Download size={17} aria-hidden="true" /> Download
            </a>
          )}
          {selfHost && (
            <a
              className={`button ${managedPrimary || app.methods.includes('browser') || app.methods.includes('download') ? 'secondary' : 'primary'}`} href="#installation"
              onClick={() => { if (installation.current) installation.current.open = true }}
            >
              <Server size={17} aria-hidden="true" /> Self-host
            </a>
          )}
          {app.links.repository && (
            <a className={`button ${managedPrimary || selfHost || app.methods.includes('browser') || app.methods.includes('download') ? 'secondary' : 'primary'}`}
              href={app.links.repository} target="_blank" rel="noopener noreferrer">
              <CodeXml size={17} aria-hidden="true" /> GitHub <ExternalLink size={14} aria-hidden="true" />
            </a>
          )}
          {!preview && <>
            {account && <Link className="button secondary" to={`/my-apps/new?catalog=${encodeURIComponent(app.slug)}`}>Add shortcut</Link>}
            <SaveButton app={app} withText /><ShareButton slug={app.slug} />
          </>}
        </div>
      </section>

      {actions.busy && <Loading label={actions.busy} />}
      <Notice error={actions.error} />
      {actions.fallback && <a className="text-link" href={actions.fallback} target="_blank" rel="noopener noreferrer">Continue to app</a>}
      {!preview && (hostingHint || options.error || installed) && (
        <div className="detail-hosting">
          {hostingHint && <p className="connection-hint">{hostingHint}</p>}
          {options.error && <button className="text-link" type="button" onClick={options.retry}>Retry local installation check</button>}
          {installed && <Link className="text-link" to={`/my-apps#installation-${installed.id}`}>Manage installation in My Apps</Link>}
        </div>
      )}

      <div className="detail-grid">
        <div className="detail-content">
          {app.screenshots.length > 0 && (
            <section aria-labelledby="screenshots">
              <h2 id="screenshots">Screenshots</h2>
              <div className="screenshots">{app.screenshots.map((screenshot, index) => (
                <ScreenshotFrame key={`${screenshot.url}-${index}`} screenshot={screenshot} />
              ))}</div>
            </section>
          )}
          {app.problem_statement && (
            <section aria-labelledby="app-problem">
              <h2 id="app-problem">What it helps with</h2>
              <p className="prose-text">{app.problem_statement}</p>
            </section>
          )}
          {app.description && (
            <section aria-labelledby="app-about">
              <h2 id="app-about">About this app</h2>
              <p className="prose-text">{app.description}</p>
            </section>
          )}
          {app.features.length > 0 && (
            <section aria-labelledby="app-features">
              <h2 id="app-features">What you can do</h2>
              <ul className="feature-list">
                {app.features.map(feature => (
                  <li key={feature}><Check size={16} aria-hidden="true" /><span>{feature}</span></li>
                ))}
              </ul>
            </section>
          )}
          {app.privacy_information && (
            <section className="privacy-box" aria-labelledby="app-privacy">
              <ShieldCheck size={22} aria-hidden="true" />
              <div><h2 id="app-privacy">Data & privacy</h2><p className="prose-text">{app.privacy_information}</p></div>
            </section>
          )}
          {(selfHost || (preview && app.installation_guide)) && (
            <details ref={installation} id="installation" className="detail-disclosure">
              <summary>Installation instructions <ChevronDown size={18} aria-hidden="true" /></summary>
              <div className="disclosure-content">
                {app.installation_guide && <p className="prose-text">{app.installation_guide}</p>}
                {app.links.self_host && <a className="text-link" href={app.links.self_host} target="_blank" rel="noopener noreferrer">
                  Open setup guide <ExternalLink size={15} aria-hidden="true" />
                </a>}
                {app.links.repository && <a className="text-link" href={app.links.repository} target="_blank" rel="noopener noreferrer">
                  GitHub repository <ExternalLink size={15} aria-hidden="true" />
                </a>}
              </div>
            </details>
          )}
        </div>
        <aside className="detail-sidebar" aria-label="Compatibility and app information">
          {Boolean(app.platforms.length || app.methods.length || app.tags.length) && (
            <div className="detail-panel">
              {app.platforms.length > 0 && (
                <div><h2>Supported platforms</h2><div className="tag-row">
                  {app.platforms.map(platform => <span className="tag" key={platform}>{platforms[platform]}</span>)}
                </div></div>
              )}
              {app.methods.length > 0 && (
                <div><h2>Ways to use it</h2><div className="tag-row">
                  {app.methods.map(method => {
                    const Icon = methodIcons[method]
                    return <span className="method-pill" key={method}><Icon size={13} aria-hidden="true" />{methods[method]}</span>
                  })}
                </div></div>
              )}
              {app.tags.length > 0 && (
                <div><h2>Tags</h2><div className="tag-row">
                  {app.tags.map(tag => <Link
                    key={tag} className="tag" to={`/explore?${new URLSearchParams({ tag })}`}
                  >{tag}</Link>)}
                </div></div>
              )}
            </div>
          )}
          <details className="detail-disclosure">
            <summary>App information <ChevronDown size={18} aria-hidden="true" /></summary>
            <div className="disclosure-content">
              <dl className="app-facts">
                {app.version && <div><dt>Version</dt><dd>{app.version}</dd></div>}
                {app.license && <div><dt>License</dt><dd>{app.license}</dd></div>}
                <div><dt>Last updated</dt><dd><time dateTime={app.updated_at}>{dateLabel.format(new Date(app.updated_at))}</time></dd></div>
              </dl>
              {app.links.documentation && <a
                className="text-link" href={app.links.documentation} target="_blank" rel="noopener noreferrer"
              >Documentation <ExternalLink size={15} aria-hidden="true" /></a>}
            </div>
          </details>
        </aside>
      </div>

      {related.length > 0 && app.category && <section className="related-apps" aria-labelledby="related">
        <div className="section-heading">
          <h2 id="related">Related apps</h2>
          <Link className="text-link" to={`/explore?category=${app.category.slug}`}>More in this category <ArrowRight size={16} aria-hidden="true" /></Link>
        </div>
        <AppGrid apps={related} />
      </section>}
    </>
  )
}

export default function Detail() {
  const { slug = '' } = useParams()
  const load = useCallback((signal: AbortSignal) => api.app(slug, signal), [slug])
  const result = useResource(load)
  usePageTitle(result.data?.name ?? 'App details')

  return (
    <div className="container page detail-page">
      <BackLink to="/explore">Explore apps</BackLink>
      {result.loading && <Loading label="Loading app…" />}
      {result.error instanceof ApiError && result.error.status === 404 ? (
        <EmptyState title="This app is unavailable" description="Browse Explore to find apps that are currently available." />
      ) : result.error && <ErrorState error={result.error} retry={result.retry} />}
      {result.data && <ListingView key={slug} app={result.data} related={result.data.related} />}
    </div>
  )
}
