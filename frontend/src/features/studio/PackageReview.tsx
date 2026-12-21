import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { PackageRelease, PackageStatus } from '../../api/contracts'
import { CopyText } from '../../components/CopyText'
import { Notice } from '../../components/Interface'
import { buildStatuses, packageReview, packageStatuses } from '../../copy'

export function PackageBadge({ status, withLabel = false }: { status: PackageStatus; withLabel?: boolean }) {
  const color = status === 'approved' ? 'published' : status === 'awaiting_approval' ? 'pending_review' : 'archived'
  return <span className={`status-badge status-${color}`}>
    {withLabel && `${packageReview.title} · `}{packageStatuses[status]}
  </span>
}

export function PackageReview({ id, slug, release, canRefresh, operator, onRefresh }: {
  id: number; slug: string; release: PackageRelease; canRefresh: boolean; operator?: 'browser' | 'terminal'
  onRefresh: (release: PackageRelease) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const { source, build, stage, manifest } = release
  const pinned = `${source.repository_url}/blob/${source.commit}/vibehub.yaml`
  const runs = `${source.repository_url}/actions/runs`
  const missingArchitectures = manifest.package.architectures.filter(arch =>
    !build.artifacts.some(artifact => artifact.architecture === arch))
  const stageCommand = `../.venv/bin/python -m runtime_agent stage-package ${slug} /path/to/artifact.zip`
  const prepareCommand = `${stageCommand} --relay-base REVIEWED_RELAY_IMAGE`

  async function refresh() {
    setBusy(true)
    setError(undefined)
    try {
      onRefresh(await api.refreshPackage(id))
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="editor-panel form-stack studio-package" aria-labelledby="package-review-heading">
      <div className="section-heading">
        <h2 id="package-review-heading">{packageReview.title}</h2><PackageBadge status={release.status} />
      </div>
      <dl className="import-facts">
        <div><dt>{packageReview.commit}</dt><dd><a className="text-link" href={`${source.repository_url}/commit/${source.commit}`}
          target="_blank" rel="noopener noreferrer">{source.commit}</a></dd></div>
        <div><dt>{packageReview.manifest}</dt><dd><a className="text-link" href={pinned} target="_blank" rel="noopener noreferrer">
          vibehub.yaml · {manifest.app.id} {manifest.app.version}
        </a><br /><code>{source.manifest_digest}</code></dd></div>
        <div><dt>{packageReview.architecture}</dt><dd>{stage ? `Linux ${stage.artifact.architecture}` : manifest.package.architectures.join(', ')}</dd></div>
        <div><dt>{packageReview.image}</dt><dd>{stage ? <code>{stage.image_id}</code> : 'Awaiting staging on this Mac'}</dd></div>
        <div><dt>Declared readiness</dt><dd>Port {manifest.http.internal_port} · {manifest.http.health_path}</dd></div>
        <div><dt>Storage</dt><dd>{manifest.storage.map(volume => volume.path).join(', ') || 'No persistent mounts declared'}</dd></div>
        {stage && <div><dt>Staged artifact</dt><dd><a href={`${runs}/${stage.run_id}/artifacts/${stage.artifact.id}`}
          className="text-link" target="_blank" rel="noopener noreferrer">GitHub Actions artifact</a><br /><code>{stage.artifact.digest}</code></dd></div>}
      </dl>
      <div className="form-stack">
        <div className="button-row" aria-live="polite">
          <strong>{buildStatuses[build.status]}</strong>
          <a className="text-link" href={build.run_id ? `${runs}/${build.run_id}` : `${source.repository_url}/actions/workflows/vibehub-package.yml`}
            target="_blank" rel="noopener noreferrer">{build.run_id ? 'View build on GitHub' : 'View workflow on GitHub'}</a>
        </div>
        {build.status === 'failed' && <p className="connection-hint">
          Open the GitHub build and check the failed job’s log. After pushing a fix, recheck compatibility and track the new commit.
        </p>}
        {build.status === 'artifact_missing' && <p className="connection-hint">
          Check artifact upload or expiry in GitHub Actions. The Mac operator needs a ZIP for the local Docker architecture.
        </p>}
        {build.status === 'artifact_ready' && missingArchitectures.length > 0 && <p className="connection-hint">
          No downloadable ZIP for Linux {missingArchitectures.join(', ')}.
        </p>}
        {build.artifacts.length > 0 && <div className="button-row">
          {build.artifacts.map(artifact => <a className="text-link" key={artifact.id} href={`${runs}/${build.run_id}/artifacts/${artifact.id}`}
            target="_blank" rel="noopener noreferrer">Download Linux {artifact.architecture} ZIP</a>)}
        </div>}
        {canRefresh && <button type="button" className="button secondary compact" disabled={busy} onClick={() => void refresh()}>
          {busy ? 'Checking GitHub Actions…' : packageReview.refresh}
        </button>}
        <Notice error={error} />
      </div>
      {canRefresh && !operator && build.artifacts.length > 0 && release.status !== 'approved' && <p className="connection-hint">
        Share the matching ZIP with the Mac operator for local review and approval.
      </p>}
      {operator === 'browser' && release.status !== 'approved' && (stage || build.artifacts.length > 0) && <div className="form-stack">
        {release.browser_review_prepared ? <p>This build is ready for review in Admin Console.</p> : build.artifacts.length > 0 && <details className="metadata-import">
          <summary>{packageReview.prepareBuild}</summary>
          <ol className="feature-list">
            <li>Download the original ZIP for this Mac’s Docker architecture.</li>
            <li>Run the command from the VibeHub <code>backend</code> directory. Replace the ZIP path and relay image reference.</li>
            <li>Open Packages in Admin Console to review and approve this build for the listing.</li>
          </ol>
          <div className="form-stack package-commands"><code>{prepareCommand}</code>
            <CopyText label="Copy preparation command" value={prepareCommand} />
          </div>
        </details>}
        <Link className={`button ${release.browser_review_prepared ? 'primary' : 'secondary'} compact`} to="/admin/packages"
          state={{ applicationId: id }}>{packageReview.reviewPrepared}</Link>
      </div>}
      {operator && release.status !== 'approved' && (stage || build.artifacts.length > 0) && <details>
        <summary>{packageReview.stageHelp}</summary>
        <div className="form-stack package-commands">
          <p>From the VibeHub <code>backend</code> directory, stage the ZIP you downloaded from GitHub Actions.</p>
          <code>{stageCommand}</code>
          {stage && <>
            <p>Review the source, manifest, and staged image before approving it with a reviewed local relay base.</p>
            <code>../.venv/bin/python -m runtime_agent approve-staged-package {slug} --image {stage.image_id} --relay-base REVIEWED_RELAY_IMAGE --approve</code>
          </>}
        </div>
      </details>}
    </section>
  )
}
