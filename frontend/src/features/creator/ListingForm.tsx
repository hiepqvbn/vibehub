import { Plus, X } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import type { AppInput, Category, LinkType, ManagedApp, Platform, Screenshot } from '../../api/contracts'
import { platforms } from '../../copy'

const linkFields: ReadonlyArray<[LinkType, string, string]> = [
  ['live', 'Live app URL', 'Public page where people can use the app'],
  ['repository', 'GitHub repository URL', 'Source repository for the app'],
  ['download', 'GitHub release URL', 'GitHub Releases page or a specific release asset'],
  ['self_host', 'Self-host guide URL', 'External setup guide, if you have one'],
  ['documentation', 'Documentation URL', 'User guide or help site'],
]

function text(form: FormData, key: string) {
  return String(form.get(key) ?? '').trim()
}

function lines(value: string): string[] {
  return value.split(/\r?\n/).map(item => item.trim()).filter(Boolean)
}

function readListing(form: FormData): AppInput {
  const urls = form.getAll('screenshot-url')
  const captions = form.getAll('screenshot-alt')
  const screenshots = urls.map((url, index) => ({ url: String(url).trim(), alt: String(captions[index]).trim() }))
    .filter(item => item.url || item.alt)
  return {
    name: text(form, 'name'), short_description: text(form, 'short_description'),
    category_id: Number(form.get('category_id')), description: text(form, 'description'),
    problem_statement: text(form, 'problem_statement'), icon_url: text(form, 'icon_url') || null,
    version: text(form, 'version'), license: text(form, 'license'),
    privacy_information: text(form, 'privacy_information'), installation_guide: text(form, 'installation_guide'),
    tags: text(form, 'tags').split(',').map(tag => tag.trim()).filter(Boolean),
    features: lines(text(form, 'features')), keywords: lines(text(form, 'keywords')), screenshots,
    platforms: form.getAll('platform').map(value => value as Platform),
    links: Object.fromEntries(linkFields.map(([key]) => [key, text(form, key) || null])),
  }
}

function Screenshots({ initial = [], onRemove }: { initial?: Screenshot[]; onRemove: () => void }) {
  const nextKey = useRef(initial.length)
  const [rows, setRows] = useState(initial.map((screenshot, id) => ({ ...screenshot, id })))
  return (
    <div className="screenshot-fields">
      {rows.map((row, index) => (
        <div className="screenshot-row" key={row.id}>
          <label className="field"><span>Screenshot {index + 1} URL</span>
            <input name="screenshot-url" type="url" maxLength={2048} defaultValue={row.url} />
          </label>
          <label className="field"><span>Image description</span>
            <input name="screenshot-alt" maxLength={160} defaultValue={row.alt} />
          </label>
          <button className="icon-button" type="button" aria-label={`Remove screenshot ${index + 1}`}
            onClick={() => {
              setRows(items => items.filter(item => item.id !== row.id))
              onRemove()
            }}
          ><X size={18} aria-hidden="true" /></button>
        </div>
      ))}
      {rows.length < 8 && <button className="button secondary compact" type="button"
        onClick={() => {
          const id = nextKey.current++
          setRows(items => [...items, { id, url: '', alt: '' }])
        }}
      ><Plus size={16} aria-hidden="true" /> Add screenshot</button>}
    </div>
  )
}

export function ListingForm({ app, categories, busy, onSave, onChange }: {
  app?: ManagedApp
  categories: Category[]
  busy: boolean
  onSave: (listing: AppInput) => void
  onChange: () => void
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSave(readListing(new FormData(event.currentTarget)))
  }
  return (
    <form className="listing-form" id="listing-form" onSubmit={submit} onInput={onChange}>
      <fieldset disabled={busy}>
        <section className="editor-panel" aria-labelledby="listing-basics">
          <h2 id="listing-basics">Listing basics</h2>
          <div className="form-stack">
            <label className="field"><span>App name</span><input name="name" autoComplete="off" required maxLength={90} defaultValue={app?.name} /></label>
            <label className="field">
              <span>Short description</span>
              <input name="short_description" required maxLength={180} defaultValue={app?.short_description} />
              <small>Describe what the app helps someone do.</small>
            </label>
            <label className="field">
              <span>Category</span>
              <select name="category_id" defaultValue={app?.category.id ?? ''} required>
                <option value="" disabled>Choose a category</option>
                {categories.map(category => <option value={category.id} key={category.id}>{category.name}</option>)}
              </select>
            </label>
            <label className="field"><span>Overview</span>
              <textarea name="description" rows={3} maxLength={6000} defaultValue={app?.description} />
            </label>
            <label className="field"><span>What problem does it solve?</span>
              <textarea name="problem_statement" rows={3} maxLength={2000} defaultValue={app?.problem_statement} />
            </label>
            <label className="field"><span>Key features</span>
              <textarea name="features" rows={3} defaultValue={app?.features.join('\n')} />
              <small>One feature per line, up to 12.</small>
            </label>
          </div>
        </section>
        <section className="editor-panel" aria-labelledby="listing-access">
          <h2 id="listing-access">Using the app</h2>
          <div className="form-stack">
            <fieldset className="platform-field">
              <legend>Supported platforms</legend>
              <div className="checkbox-grid">
                {Object.entries(platforms).map(([value, label]) => (
                  <label key={value} className="checkbox-option">
                    <input name="platform" type="checkbox" value={value} defaultChecked={app?.platforms.includes(value as Platform)} />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            {linkFields.map(([key, label, hint]) => (
              <label className="field" key={key}>
                <span>{label}</span>
                <input name={key} type="url" maxLength={2048} defaultValue={app?.links[key] ?? ''} />
                <small>{hint}</small>
              </label>
            ))}
            <label className="field"><span>Installation instructions</span>
              <textarea name="installation_guide" rows={4} maxLength={9000} defaultValue={app?.installation_guide} />
              <small>Plain text. A self-host listing also needs a GitHub repository link.</small>
            </label>
            <label className="field"><span>Data storage & privacy</span>
              <textarea name="privacy_information" rows={3} maxLength={2500} defaultValue={app?.privacy_information} />
              <small>Say where data is stored and who can access it.</small>
            </label>
            <div className="fields-two">
              <label className="field"><span>Version</span><input name="version" maxLength={40} defaultValue={app?.version} /></label>
              <label className="field"><span>License</span><input name="license" maxLength={80} defaultValue={app?.license} /></label>
            </div>
          </div>
        </section>
        <section className="editor-panel" aria-labelledby="listing-appearance">
          <h2 id="listing-appearance">Images & discovery</h2>
          <div className="form-stack">
            <label className="field"><span>App icon URL</span><input name="icon_url" type="url" maxLength={2048} defaultValue={app?.icon_url ?? ''} /></label>
            <Screenshots initial={app?.screenshots} onRemove={onChange} />
            <label className="field"><span>Tags</span><input name="tags" defaultValue={app?.tags.join(', ')} />
              <small>Separate up to 12 tags with commas.</small>
            </label>
            <label className="field"><span>Search phrases</span><textarea name="keywords" rows={3} defaultValue={app?.keywords.join('\n')} />
              <small>Enter phrases people might search for, one per line.</small>
            </label>
          </div>
        </section>
      </fieldset>
      <button className="button primary" type="submit" disabled={busy}>{busy ? 'Saving…' : app ? 'Save changes' : 'Save draft'}</button>
    </form>
  )
}
