import { LayoutGrid, LogOut } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { EmptyState, ErrorState, Loading, Notice, PageIntro } from '../../components/Interface'
import { usePageTitle } from '../../utils/resources'
import { useAuth } from '../creator/AuthContext'

export function PersonalGate() {
  const auth = useAuth()
  const location = useLocation()
  if (auth.loading) return <div className="container page"><Loading /></div>
  if (auth.error) return <div className="container page"><ErrorState error={auth.error} retry={auth.retry} /></div>
  if (auth.account) return <Outlet />
  const accountPage = location.pathname === '/account'
  return (
    <div className="container page">
      <PageIntro title={accountPage ? 'Account' : 'My Apps'} />
      <EmptyState icon={LayoutGrid} title="Sign in to continue"
        description={accountPage ? 'Use your VibeHub account to manage your preferences.' : 'Connect your everyday apps and keep your shortcuts together.'}>
        <Link className="button primary" to="/sign-in" state={{ returnTo: location.pathname + location.search }}>Sign in</Link>
      </EmptyState>
    </div>
  )
}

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
          {account.role === 'creator' && <Link className="button secondary" to="/creator">Creator dashboard</Link>}
          <button className="button secondary" disabled={busy} type="button" onClick={() => {
            void change(auth.signOut, () => navigate('/', { replace: true }))
          }}><LogOut size={16} aria-hidden="true" /> Sign out</button>
        </div>
      </section>
    </div>
  )
}
