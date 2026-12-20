import { Pencil, Plus, Trash2, UserRoundPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api } from '../../api/client'
import type { Account, Category, IconKey, InvitedRole } from '../../api/contracts'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { categoryIcons } from '../../copy'
import { usePageTitle, useResource } from '../../utils/resources'
import { CategoryGlyph } from '../catalog/AppCard'
import { useCatalog } from '../catalog/CatalogContext'

export function CategoriesAdmin() {
  usePageTitle('Categories')
  const catalog = useCatalog()
  const [editing, setEditing] = useState<Category>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [message, setMessage] = useState('')

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    setBusy(true)
    setError(undefined)
    setMessage('')
    try {
      await api.saveCategory({
        name: String(values.get('name')), description: String(values.get('description')),
        icon: String(values.get('icon')) as IconKey, position: Number(values.get('position')),
      }, editing?.id)
      setMessage(editing ? 'Category updated.' : 'Category added.')
      setEditing(undefined)
      form.reset()
      catalog.retry()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  async function remove(category: Category) {
    if (!window.confirm(`Delete the category “${category.name}”?`)) return
    setBusy(true)
    setError(undefined)
    setMessage('')
    try {
      await api.deleteCategory(category.id)
      if (editing?.id === category.id) setEditing(undefined)
      setMessage('Category deleted.')
      catalog.retry()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageIntro title="Categories" description="Organize apps around the everyday needs visitors browse for." />
      <Notice error={error}>{message}</Notice>
      {catalog.loading && !catalog.data && <Loading label="Loading categories…" />}
      {catalog.error && <ErrorState error={catalog.error} retry={catalog.retry} />}
      <div className="admin-columns">
        {catalog.data?.categories.length ? <ul className="listing-list">
          {catalog.data.categories.map(category => (
            <li className="admin-row" key={category.id}>
              <span className={`category-glyph theme-${category.icon}`}><CategoryGlyph icon={category.icon} /></span>
              <div className="listing-label"><strong>{category.name}</strong><p>{category.description}</p></div>
              <button className="icon-button" type="button" aria-label={`Edit ${category.name}`} disabled={busy} onClick={() => {
                setEditing(category)
                setError(undefined)
                setMessage('')
                requestAnimationFrame(() => document.getElementById('category-name')?.focus())
              }}><Pencil size={17} aria-hidden="true" /></button>
              <button className="icon-button delete-control" type="button" aria-label={`Delete ${category.name}`} disabled={busy}
                onClick={() => remove(category)}><Trash2 size={17} aria-hidden="true" /></button>
            </li>
          ))}
        </ul> : catalog.data && <EmptyState title="No categories yet" description="Add a category to give new listings a home." />}
        <form className="editor-panel form-stack" key={editing?.id ?? 'new'} onSubmit={save}>
          <h2>{editing ? 'Edit category' : 'Add category'}</h2>
          <label className="field"><span>Name</span><input id="category-name" name="name" required maxLength={60} defaultValue={editing?.name} /></label>
          <label className="field"><span>Short description</span><input name="description" maxLength={100} defaultValue={editing?.description} /></label>
          <div className="fields-two">
            <label className="field"><span>Icon</span><select name="icon" defaultValue={editing?.icon ?? 'tools'}>
              {Object.entries(categoryIcons).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select></label>
            <label className="field"><span>Display order</span>
              <input name="position" type="number" required min={0} max={1000} defaultValue={editing?.position ?? 100} />
            </label>
          </div>
          <div className="button-row">
            <button className="button primary" type="submit" disabled={busy}>
              {!editing && <Plus size={17} aria-hidden="true" />}{editing ? 'Save category' : 'Add category'}
            </button>
            {editing && <button className="button secondary" type="button" disabled={busy} onClick={() => setEditing(undefined)}>Cancel</button>}
          </div>
        </form>
      </div>
    </>
  )
}

export function AccountsAdmin() {
  usePageTitle('Account access')
  const accounts = useResource(api.accounts)
  const policy = useResource(api.accountPolicy)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [message, setMessage] = useState('')

  async function change(call: () => Promise<Account>, success: (account: Account) => string) {
    setBusy(true)
    setError(undefined)
    setMessage('')
    try {
      const updated = await call()
      accounts.retry()
      setMessage(success(updated))
      return true
    } catch (failure) {
      setError(failure)
      return false
    } finally {
      setBusy(false)
    }
  }

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const success = await change(() => api.inviteAccount({
      username: String(values.get('username')), display_name: String(values.get('display_name')),
      password: String(values.get('password')), role: String(values.get('role')) as InvitedRole,
    }), account => `Account created for ${account.display_name}.`)
    if (success) form.reset()
  }

  return (
    <>
      <PageIntro title="Account access" description="Invite people to use My Apps or publish catalog listings." />
      <Notice error={error}>{message}</Notice>
      <div className="admin-columns">
        <div>
          {accounts.loading && !accounts.data && <Loading label="Loading accounts…" />}
          {accounts.error && <ErrorState error={accounts.error} retry={accounts.retry} />}
          {accounts.data && (accounts.data.length ? <ul className="listing-list">
            {accounts.data.map(account => (
              <li className="admin-row" key={account.id}>
                <div className="listing-label">
                  <strong>{account.display_name}</strong>
                  <p>@{account.username} · {account.role === 'creator' ? 'Creator' : 'User'} · {account.is_active ? 'Active' : 'Access disabled'}</p>
                </div>
                <button className="button secondary compact" type="button" disabled={busy}
                  onClick={() => change(
                    () => api.setAccess(account.id, !account.is_active),
                    updated => updated.is_active ? 'Account access enabled.' : 'Account access disabled.',
                  )}
                >{account.is_active ? 'Disable access' : 'Enable access'}</button>
              </li>
            ))}
          </ul> : <EmptyState icon={UserRoundPlus} title="No invited accounts yet" description="Use the form to add a trusted user or creator." />)}
        </div>
        <form className="editor-panel form-stack" onSubmit={invite}>
          <h2>Invite account</h2>
          <label className="field"><span>Display name</span><input name="display_name" required maxLength={80} /></label>
          <label className="field"><span>Username</span><input
            name="username" required minLength={3} maxLength={40} autoComplete="off" autoCapitalize="none" spellCheck={false}
          /></label>
          <label className="field"><span>Initial password</span>
            <input name="password" type="password" required minLength={policy.data?.minimum_length} maxLength={128} autoComplete="new-password" />
            {policy.data && <small>Minimum {policy.data.minimum_length} {policy.data.minimum_length === 1 ? 'character' : 'characters'}.</small>}
          </label>
          <label className="field"><span>Role</span>
            <select name="role" defaultValue="user">
              <option value="user">User</option>
              <option value="creator">Creator</option>
            </select>
          </label>
          {policy.error && <ErrorState error={policy.error} retry={policy.retry} />}
          <button className="button primary" type="submit" disabled={busy || !policy.data}><UserRoundPlus size={17} aria-hidden="true" /> Create account</button>
        </form>
      </div>
    </>
  )
}
