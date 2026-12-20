import { KeyRound } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import type { SessionAccount } from '../../api/contracts'
import { BackLink, Notice } from '../../components/Interface'
import { usePageTitle } from '../../utils/resources'
import { useAuth } from './AuthContext'

function destination(account: SessionAccount, requested: unknown) {
  if (typeof requested === 'string') {
    if (/^\/(my-apps|account)(?:[/?]|$)/.test(requested)) return requested
    if (account.role === 'admin' && /^\/admin(?:\/|$)/.test(requested)) return requested
    if (account.role === 'creator' && /^\/creator(?:\/|$)/.test(requested)) return requested
  }
  if (account.start_in_my_apps) return '/my-apps'
  return account.role === 'admin' ? '/admin' : account.role === 'creator' ? '/creator' : '/'
}

export default function SignIn() {
  usePageTitle('Sign in')
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const requested: unknown = location.state?.returnTo
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setPending(true)
    setError(undefined)
    try {
      const account = await auth.signIn(String(form.get('username')), String(form.get('password')))
      navigate(destination(account, requested), { replace: true })
    } catch (failure) {
      setError(failure)
    } finally {
      setPending(false)
    }
  }

  if (auth.account) return <Navigate to={destination(auth.account, requested)} replace />
  return (
    <div className="container page">
      <BackLink to="/">Back to home</BackLink>
      <div className="signin">
        <div className="empty-icon"><KeyRound size={23} aria-hidden="true" /></div>
        <h1>Sign in</h1>
        <p>Sign in with the account provided by your VibeHub administrator.</p>
        <form className="form-stack" onSubmit={submit}>
          <label className="field"><span>Username</span>
            <input name="username" required maxLength={40} autoComplete="username" autoCapitalize="none" spellCheck={false} />
          </label>
          <label className="field"><span>Password</span>
            <input name="password" type="password" required maxLength={128} autoComplete="current-password" />
          </label>
          <Notice error={error} />
          <button className="button primary" type="submit" disabled={pending}>{pending ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </div>
    </div>
  )
}
