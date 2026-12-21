import { useCallback, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { api } from '../../api/client'
import type { LocalPackageReview, PackageConsoleData, PreparedPackage } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { manifestProfiles, packageReview, statuses } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'

function ManifestFacts({ item }: { item: LocalPackageReview }) {
  const { manifest } = item
  const facts = [
    ['Application ID', manifest.app.id], ['Package version', manifest.app.version],
    ['Manifest specification', manifest.spec_version], ['Runtime profile', manifestProfiles[item.profile]],
    ['Architecture', `Linux ${item.architecture} · declared ${manifest.package.architectures.join(', ')}`],
    ['Health check', `Port ${manifest.http.internal_port} · ${manifest.http.health_path}`],
    ['Declared network', `Ingress ${manifest.network.ingress} · egress ${manifest.network.egress}`],
    ['Effective network', 'Browser access on this Mac · outbound network denied'],
    ...(item.user ? [['Container user and group', item.user]] : []),
    ['Storage mounts', manifest.storage.map(volume => volume.path).join(', ') || 'None'],
    ['Declared authentication', manifest.authentication.mode === 'none' ? 'No app sign-in' : 'App-managed sign-in'],
    ['Configuration keys', manifest.configuration.map(variable =>
      `${variable.key}${variable.required ? ' (required)' : ''}${variable.secret ? ' (secret)' : ''}`).join(', ') || 'None'],
    [packageReview.image, item.image_id], ['Relay image ID', item.relay_image_id],
    ...(item.manifest_digest ? [['Reviewed manifest digest', item.manifest_digest]] : []),
  ]
  return <dl className="import-facts">{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
}

function CreatorBuildFacts({ source }: { source: NonNullable<LocalPackageReview['creator_build']> }) {
  const { repository_url: url, commit, run_id, artifact_id, artifact_digest } = source
  const run = `${url}/actions/runs/${run_id}`
  return <dl className="import-facts">
    <div><dt>Repository</dt><dd><a className="text-link" href={url} target="_blank" rel="noopener noreferrer">{url}</a></dd></div>
    <div><dt>{packageReview.commit}</dt><dd><a className="text-link" href={`${url}/commit/${commit}`}
      target="_blank" rel="noopener noreferrer">{commit}</a></dd></div>
    <div><dt>Creator artifact</dt><dd><a className="text-link" href={`${run}/artifacts/${artifact_id}`}
      target="_blank" rel="noopener noreferrer">GitHub Actions ZIP</a></dd></div>
    <div><dt>Artifact digest</dt><dd><code>{artifact_digest}</code></dd></div>
  </dl>
}

function ReviewPackage({ id, candidate, onApproval }: { id: string; candidate?: PreparedPackage; onApproval: () => void }) {
  const isCandidate = !!candidate
  const load = useCallback((signal: AbortSignal) => api.inspectPackage(id, isCandidate, signal), [id, isCandidate])
  const result = useResource(load)
  const item = result.data
  const listing = candidate?.application
  const matchesListing = item?.creator_build ? item.creator_build.application_id === listing?.id : !listing
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)

  async function approve(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!item?.review_token || !matchesListing || !confirmed || busy || result.loading) return
    setBusy(true)
    try {
      await api.approveCandidate(id, item.review_token)
      onApproval()
    } catch (failure) {
      setConfirmed(false)
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return <div className="form-stack">
    {result.loading && <Loading label="Loading package review…" />}
    {result.error && <ErrorState error={result.error} retry={result.retry} />}
    {item?.creator_build && <CreatorBuildFacts source={item.creator_build} />}
    {item && <ManifestFacts item={item} />}
    {candidate && item && <form className="form-stack" onSubmit={approve}>
      {!matchesListing && <Notice>Refresh Packages to confirm the listing for this build.</Notice>}
      {listing && <p>Approval links the reviewed images to <strong>{listing.name}</strong>.</p>}
      <Notice error={error} />
      {error ? <button className="text-link" type="button" onClick={() => { setError(undefined); result.retry() }}>Review again</button> : (
        <>
          <label className="checkbox-option">
            <input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} disabled={busy} />
            I reviewed this manifest and trust these exact local images.
          </label>
          <button className="button primary" type="submit"
            disabled={busy || !confirmed || !matchesListing || !item.review_token || result.loading}>
            {busy ? 'Approving…' : listing ? packageReview.approveForListing : 'Approve package'}
          </button>
        </>
      )}
    </form>}
  </div>
}

function AssociatePackage({ pkg, apps, preferred, onLinked }: {
  pkg: PackageConsoleData['packages'][number]; apps: PackageConsoleData['applications'];
  preferred?: number; onLinked: (name: string) => void
}) {
  const [selected, setSelected] = useState(pkg.application?.id ?? preferred ?? 0)
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const options = pkg.legacy && pkg.application ? [pkg.application] : apps

  async function associate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || !confirmed || busy) return
    setBusy(true)
    try {
      const app = await api.associatePackage(pkg.id, selected)
      onLinked(app.name)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form-stack" onSubmit={associate}>
      <label className="field"><span>Associate with application</span>
        <select required value={selected || ''} onChange={event => {
          setSelected(Number(event.target.value))
          setConfirmed(false)
        }} disabled={busy}>
          <option value="">Choose a listing</option>
          {options.map(app => <option value={app.id} key={app.id}>{app.name} · {statuses[app.status]}</option>)}
        </select>
      </label>
      <label className="checkbox-option">
        <input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} disabled={busy || !selected} />
        I reviewed this package and confirmed it belongs with this listing.
      </label>
      <Notice error={error} />
      <button type="submit" className="button primary" disabled={busy || !selected || !confirmed}>Associate package</button>
    </form>
  )
}

export function PackagesAdmin() {
  usePageTitle('Packages')
  const result = useResource(api.adminPackages)
  const data = result.data
  const location = useLocation()
  const preferred = typeof location.state?.applicationId === 'number' ? location.state.applicationId : undefined
  const [reviewing, setReviewing] = useState<string>()
  const [message, setMessage] = useState('')
  const [installListing, setInstallListing] = useState<number>()
  const candidates = [...(data?.candidates ?? [])]
  if (preferred) candidates.sort((a, b) => Number(b.application?.id === preferred) - Number(a.application?.id === preferred))

  function saved(text: string, installation?: number) {
    setMessage(text)
    setInstallListing(installation)
    setReviewing(undefined)
    result.retry()
  }

  return (
    <>
      <PageIntro title="Packages" description="Review trusted local packages and choose which applications can use them.">
        <button type="button" className="button secondary" onClick={result.retry} disabled={result.loading}>Refresh packages</button>
      </PageIntro>
      {result.loading && <Loading label="Checking local packages…" />}
      {result.error && <ErrorState error={result.error} retry={result.retry} />}
      {data?.reason && <Notice>{data.reason}</Notice>}
      {message && <Notice>{message}</Notice>}
      {installListing && <Link className="button primary" to={`/my-apps/install/studio/${installListing}`}>
        {packageReview.installPrivately}
      </Link>}
      {data?.enabled && <>
        {!data.gui_approval && !data.reason && <p className="connection-hint">
          Set <code>VIBEHUB_RUNTIME_GUI_APPROVAL=true</code> in the local environment and restart VibeHub and the runtime agent to enable browser review.
        </p>}
        {data.gui_approval && <section className="admin-form form-stack" aria-labelledby="prepared-packages">
          <h2 id="prepared-packages">Prepared packages</h2>
          {!candidates.length && <p className="connection-hint">Prepare a trusted local image or stage a creator ZIP with its relay image. Return here and refresh to review it.</p>}
          {candidates.map(pkg => <div className="editor-panel form-stack" key={pkg.id}>
            <strong>{pkg.name}</strong><p>Version {pkg.version} · Linux {pkg.architecture}</p>
            {pkg.application && <p>Prepared for <strong>{pkg.application.name}</strong></p>}
            <button className="button secondary" type="button" aria-expanded={reviewing === pkg.id}
              onClick={() => setReviewing(reviewing === pkg.id ? undefined : pkg.id)}>
              {pkg.application ? packageReview.reviewPrepared : 'Review prepared package'}
            </button>
            {reviewing === pkg.id && <ReviewPackage id={pkg.id} candidate={pkg} onApproval={() => pkg.application
              ? saved(`Package approved for ${pkg.application.name}.`, pkg.can_install ? pkg.application.id : undefined)
              : saved('Package approved. You can now associate it with a listing.')} />}
          </div>)}
        </section>}
        <section className="admin-form form-stack" aria-labelledby="approved-packages">
          <h2 id="approved-packages">Approved packages</h2>
          {!data.packages.length && <EmptyState title="No approved packages" description="Local approvals appear here once reviewed." />}
          {data.packages.map(pkg => <div className="editor-panel form-stack" key={pkg.id}>
            <div className="package-admin-title"><div><strong>{pkg.name}</strong><p>Version {pkg.version} · {pkg.app_id}</p></div>
              <span className={`status-badge ${pkg.available ? 'status-published' : 'status-archived'}`}>
                {pkg.available ? 'Available' : 'Temporarily unavailable'}
              </span>
            </div>
            {pkg.application && <p>{pkg.legacy ? 'Existing listing link' : 'Associated application'} · <strong>{pkg.application.name}</strong></p>}
            {pkg.associated && !pkg.application && <p>Associated with a listing outside this view.</p>}
            {pkg.reason && <p className="connection-hint">{pkg.reason}</p>}
            <button type="button" className="button secondary" aria-expanded={reviewing === pkg.id}
              onClick={() => setReviewing(reviewing === pkg.id ? undefined : pkg.id)}>Inspect approved package</button>
            {reviewing === pkg.id && <ReviewPackage id={pkg.id} onApproval={result.retry} />}
            {!pkg.associated && (!pkg.legacy || pkg.application) && data.applications.length > 0 && (
              <AssociatePackage pkg={pkg} apps={data.applications}
                preferred={data.applications.some(app => app.id === preferred) ? preferred : undefined}
                onLinked={name => saved(`Package associated with ${name}.`)} />
            )}
          </div>)}
        </section>
      </>}
    </>
  )
}
