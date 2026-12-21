import { Check, Copy } from 'lucide-react'
import { useState } from 'react'
import type { CheckStatus, CompatibilityCheck, CompatibilityReport, PackageRelease, RepositorySource, SourcePreview } from '../../api/contracts'
import { checkStatuses, compatibilityCopy, compatibilityGroups, compatibilityStatuses, manifestProfiles, packageReview } from '../../copy'
import { installationImpact, integrationPrompt } from './integrationPrompt'

const badge: Record<CheckStatus, string> = {
  passed: 'status-published', needs_attention: 'status-rejected', missing: 'status-pending_review',
  unsupported: 'status-rejected', unverified: 'status-archived',
}

function CopyText({ label, value, primary = false }: { label: string; value: string; primary?: boolean }) {
  const [copyState, setCopyState] = useState<{ value: string; result: 'copied' | 'manual' }>()
  const result = copyState?.value === value ? copyState.result : undefined

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setCopyState({ value, result: 'copied' })
    } catch {
      setCopyState({ value, result: 'manual' })
    }
  }

  return (
    <div className="form-stack">
      <button type="button" className={`button ${primary ? 'primary' : 'secondary'} compact`} onClick={() => void copy()}>
        {result === 'copied' ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}{label}
      </button>
      {result === 'copied' && <span role="status" className="connection-hint">Copied to clipboard.</span>}
      {result === 'manual' && <label className="field"><span>Select and copy the text</span>
        <textarea readOnly rows={6} value={value} ref={element => { element?.focus(); element?.select() }} />
      </label>}
    </div>
  )
}

function CheckDetails({ check }: { check: CompatibilityCheck }) {
  return <>
    <p>{check.detail}</p>
    {check.why && <p>{check.why}</p>}
    {check.action && <p>{check.action}</p>}
    {check.blocks && <p><strong>{installationImpact(check)}</strong></p>}
  </>
}

function currentCheck(check: CompatibilityCheck, release: PackageRelease | undefined): CompatibilityCheck {
  if (check.key === 'approval' && release?.status === 'approved') {
    return { ...check, status: 'passed', detail: 'The operator approved the exact image for this commit.', blocks: null }
  }
  if (check.key === 'image' && release?.stage) {
    return { ...check, status: 'passed', detail: 'The staged image metadata matched the pinned source, manifest and local engine.' }
  }
  return check
}

export function CompatibilityPanel({ report, source, repository, release, nextAction }: {
  report: CompatibilityReport; source?: SourcePreview; repository?: RepositorySource
  release?: PackageRelease; nextAction?: string
}) {
  const result = compatibilityStatuses[report.status]
  const commit = source?.commit ?? report.commit
  const repositoryUrl = repository?.repository_url ?? source?.repository_url
  const reviewed = commit && release?.source.commit === commit && release.source.profile === report.profile ? release : undefined
  const checks = report.checks.map(check => currentCheck(check, reviewed))
  const issue = checks.find(check => check.group !== 'verification' && (
    ['missing', 'unsupported', 'needs_attention'].includes(check.status) ||
    (check.status === 'unverified' && check.blocks && check.key !== 'artifacts')
  ))
  const fallbackAction = report.status === 'unavailable'
    ? 'Recheck the repository or inspect a local manifest.'
    : reviewed ? 'Continue in Package review below.' : 'Have the Mac operator review a matching local image.'
  const text = [
    'VibeHub compatibility report', manifestProfiles[report.profile], result,
    ...(repositoryUrl && commit ? [`${repositoryUrl}/commit/${commit}`] : []),
    ...(source?.manifest_digest ? [source.manifest_digest] : []),
    ...Object.entries(compatibilityGroups).flatMap(([group, label]) => {
      const selected = checks.filter(check => (check.group ?? 'application') === group)
      return selected.length ? [label, ...selected.map(check => [
        `${check.label} · ${checkStatuses[check.status]}`, check.detail, check.why, check.action, installationImpact(check),
      ].filter(Boolean).join('\n'))] : []
    }),
  ].join('\n\n')

  return (
    <section className="editor-panel form-stack" aria-labelledby="compatibility-report">
      <h2 id="compatibility-report">{compatibilityCopy.report}</h2>
      <p className="import-result"><strong>{result}</strong><span>{manifestProfiles[report.profile]}</span></p>
      <p className="connection-hint">{compatibilityCopy.sharing}</p>
      {issue ? <div className="compatibility-next">
        <strong>{issue.label} · {checkStatuses[issue.status]}</strong>
        <CheckDetails check={issue} />
      </div> : <p className="compatibility-next">{nextAction ?? fallbackAction}</p>}
      <IntegrationPrompt report={report} repository={repositoryUrl} commit={commit ?? undefined}
        primary={!!issue && issue.status !== 'unverified'} />
      <p className="connection-hint">{compatibilityCopy.staticChecks}</p>
      <div className="compatibility-groups">
        {Object.entries(compatibilityGroups).map(([group, label]) => {
          const selected = checks.filter(check => (check.group ?? 'application') === group)
          if (selected.length === 0 && group !== 'application') return null
          return <details key={group}>
            <summary>{label}</summary>
            {group === 'application' && repositoryUrl && <dl className="import-facts">
              <div><dt>Repository</dt><dd><a className="text-link" href={repositoryUrl} target="_blank" rel="noopener noreferrer">{repositoryUrl}</a></dd></div>
              {repository?.repository_id && <div><dt>GitHub repository ID</dt><dd>{repository.repository_id}</dd></div>}
              {commit && <div><dt>{packageReview.commit}</dt><dd>
                <a className="text-link" href={`${repositoryUrl}/commit/${commit}`} target="_blank" rel="noopener noreferrer">{commit}</a>
              </dd></div>}
              {repository?.release_tag && <div><dt>Latest release tag</dt><dd>{repository.release_tag}</dd></div>}
              {source?.manifest_digest && <div><dt>Manifest digest</dt><dd><code>{source.manifest_digest}</code></dd></div>}
            </dl>}
            {group === 'build' && repositoryUrl && report.build_run_id && <a className="text-link"
              href={`${repositoryUrl}/actions/runs/${report.build_run_id}`} target="_blank" rel="noopener noreferrer">View inspected GitHub Actions run</a>}
            <ul className="compatibility-checks">
              {selected.map(check => <li key={check.label}>
                <div><strong>{check.label}</strong><span className={`status-badge ${badge[check.status]}`}>{checkStatuses[check.status]}</span></div>
                <CheckDetails check={check} />
              </li>)}
            </ul>
          </details>
        })}
      </div>
      <CopyText label="Copy compatibility report" value={text} />
    </section>
  )
}

export function IntegrationPrompt({ report, repository, commit, primary = false }: {
  report?: CompatibilityReport; repository?: string; commit?: string; primary?: boolean
}) {
  const prompt = integrationPrompt(report, repository, commit)
  return (
    <div className="form-stack">
      <CopyText label={compatibilityCopy.copyPrompt} value={prompt} primary={primary} />
      <details className="metadata-import">
        <summary>{compatibilityCopy.prompt}</summary>
        <p className="connection-hint">Paste this into a new Codex conversation in your application repository.</p>
        <pre className="prompt-text">{prompt}</pre>
      </details>
    </div>
  )
}
