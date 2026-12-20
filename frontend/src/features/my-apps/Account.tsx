import { LogOut } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Notice, PageIntro } from '../../components/Interface'
import { roleLabels } from '../../copy'
import { usePageTitle } from '../../utils/resources'
import { useAuth } from '../auth/AuthContext'

export function AccountPage() {
  usePageTitle('Account')
  const auth = useAuth()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [message, setMessage] = useState('')

  async function change(action: () => Promise<void>, success: () => void) {
    setBusy(true)
    setError(undefined)
    setMessage('')
    try {
      await action()
      success()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  const account = auth.account
  if (!account) return null
  return (
    <div className="container page">
      <PageIntro title="Account" description={`Signed in as ${account.display_name}`} />
      <section className="editor-panel connection-form form-stack" aria-labelledby="preferences">
        <p className="connection-hint">@{account.username} · {roleLabels[account.role]}</p>
        <h2 id="preferences">Preferences</h2>
        <label className="checkbox-option">
          <input type="checkbox" checked={account.start_in_my_apps} disabled={busy}
            onChange={event => {
              const checked = event.target.checked
              void change(() => auth.setStartPage(checked), () => setMessage('Preference saved.'))
            }} />
          Open My Apps after signing in
        </label>
        <Notice error={error}>{message}</Notice>
        <div className="button-row">
          <button className="button secondary" disabled={busy} type="button" onClick={() => {
            void change(auth.signOut, () => navigate('/', { replace: true }))
          }}><LogOut size={16} aria-hidden="true" /> Sign out</button>
        </div>
      </section>
    </div>
  )
}
