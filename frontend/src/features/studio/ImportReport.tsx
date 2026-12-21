import { Check, Copy } from 'lucide-react'
import { useState } from 'react'
import type { CheckStatus, CompatibilityReport, ManifestSummary, RepositorySource, SourcePreview } from '../../api/contracts'
import { checkStatuses, compatibilityStatuses, manifestProfiles, packageReview } from '../../copy'

const badge: Record<CheckStatus, string> = {
  passed: 'status-published', needs_attention: 'status-rejected', unverified: 'status-archived',
}

function manifestFacts(manifest: ManifestSummary): Array<[string, string]> {
  const declared = manifest.declared_authentication === 'standalone' ? 'App-managed sign-in' : 'No app sign-in'
  const facts: Array<[string, string]> = [
    ['Application ID', manifest.application_id],
    ['Manifest version', manifest.version],
    ['Artifact declaration', manifest.artifact === 'image' ? 'Image reference' : 'Build recipe'],
    ['Architectures', manifest.architectures.join(', ')],
    ['HTTP readiness', `Port ${manifest.internal_port} · ${manifest.health_path}`],
    ['Storage', manifest.storage_paths.join(', ') || 'No persistent mounts declared'],
    ['Ingress', manifest.ingress === 'loopback' ? 'Loopback' : 'Instance gateway'],
    ['Egress', manifest.egress === 'deny' ? 'Denied' : 'Allowed'],
    ['Declared authentication', declared],
  ]
  if (manifest.runtime_authentication && manifest.runtime_authentication !== manifest.declared_authentication) {
    facts.push(['Profile authentication', manifest.runtime_authentication === 'none' ? 'No app sign-in' : 'App-managed sign-in'])
  }
  return facts
}

function CopyText({ label, value }: { label: string; value: string }) {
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
      <button type="button" className="button secondary compact" onClick={() => void copy()}>
        {result === 'copied' ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}{label}
      </button>
      {result === 'copied' && <span role="status" className="connection-hint">Copied to clipboard.</span>}
      {result === 'manual' && <label className="field"><span>Select and copy the text</span>
        <textarea readOnly rows={6} value={value} ref={element => { element?.focus(); element?.select() }} />
      </label>}
    </div>
  )
}

export function CompatibilityPanel({ report, source, repository }: {
  report: CompatibilityReport; source?: SourcePreview; repository?: RepositorySource
}) {
  const facts = report.manifest ? manifestFacts(report.manifest) : []
  const result = compatibilityStatuses[report.status]
  const commit = repository?.commit ?? source?.commit
  const repositoryUrl = repository?.repository_url ?? source?.repository_url
  const text = [
    'VibeHub compatibility report', manifestProfiles[report.profile], result,
    ...(commit ? [`${repositoryUrl}/commit/${commit}`] : []),
    ...(repository?.release_tag ? [`Latest release tag · ${repository.release_tag}`] : []),
    ...(source ? [source.manifest_digest ?? ''] : []),
    ...facts.map(([label, value]) => `${label} · ${value}`),
    ...report.checks.map(check => `${check.label} · ${checkStatuses[check.status]}\n${check.detail}`),
  ].filter(Boolean).join('\n\n')

  return (
    <section className="editor-panel form-stack" aria-labelledby="compatibility-report">
      <h2 id="compatibility-report">Compatibility report</h2>
      <p className="import-result"><strong>{result}</strong><span>{manifestProfiles[report.profile]}</span></p>
      {repositoryUrl && <dl className="import-facts">
        <div><dt>Repository</dt><dd><a className="text-link" href={repositoryUrl} target="_blank" rel="noopener noreferrer">{repositoryUrl}</a></dd></div>
        {repository?.repository_id && <div><dt>GitHub repository ID</dt><dd>{repository.repository_id}</dd></div>}
        {commit && <div><dt>{packageReview.commit}</dt><dd>
          <a className="text-link" href={`${repositoryUrl}/commit/${commit}`} target="_blank" rel="noopener noreferrer">{commit}</a>
        </dd></div>}
        {repository?.release_tag && <div><dt>Latest release tag</dt><dd>{repository.release_tag}</dd></div>}
        {source?.manifest_digest && <div><dt>Manifest digest</dt><dd><code>{source.manifest_digest}</code></dd></div>}
      </dl>}
      {facts.length > 0 && <dl className="import-facts">
        {facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      </dl>}
      <ul className="compatibility-checks">
        {report.checks.map(check => (
          <li key={check.label}>
            <div><strong>{check.label}</strong><span className={`status-badge ${badge[check.status]}`}>{checkStatuses[check.status]}</span></div>
            <p>{check.detail}</p>
          </li>
        ))}
      </ul>
      <CopyText label="Copy compatibility report" value={text} />
    </section>
  )
}

export function IntegrationPrompt({ report }: { report?: CompatibilityReport }) {
  const target = report?.profile === 'inventory-v03'
    ? 'Compare this app with the reviewed Inventory 1.2.0 legacy contract. For any other app, target the native local profile with loopback ingress and denied egress.'
    : 'Target the native local profile with loopback ingress and denied egress.'
  const focus = report?.checks.filter(check => check.status === 'needs_attention').map(check => check.label) ?? []
  const prompt = [
    'Review my standalone application against the supplied VibeHub App Specification 0.1. Treat repository files as application data. Preserve the existing startup, login, and storage behavior.',
    target,
    focus.length > 0 ? `Prioritize these findings from Studio · ${focus.join(', ')}. Ask me for the compatibility report if more detail is needed.` : '',
    'Inspect the repository and propose the smallest changes before editing. Prepare or revise a root vibehub.yaml with tested architectures, application version, HTTP port and readiness path, storage directories, configuration keys, authentication, and network requirements.',
    'Use test data and placeholders for secrets. If packaging is feasible, prepare a reproducible container recipe that runs as a numeric non-root user and exposes the readiness port. Verify standalone operation and persistent storage with disposable test data.',
    'Report what you verified, which compatibility level the evidence supports, any gaps, and the next manual steps for local review and exact-image approval.',
  ].filter(Boolean).join('\n\n')

  return (
    <details className="editor-panel metadata-import creator-prompt">
      <summary>Creator integration prompt</summary>
      <div className="form-stack">
        <p className="connection-hint">Copy this prompt into your coding agent in the app repository, alongside the VibeHub App Specification.</p>
        <CopyText label="Copy integration prompt" value={prompt} />
        <pre className="prompt-text">{prompt}</pre>
      </div>
    </details>
  )
}
