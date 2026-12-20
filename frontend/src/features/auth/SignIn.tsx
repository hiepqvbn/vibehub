import { KeyRound, UserRoundPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import type { SessionAccount } from '../../api/contracts'
import { BackLink, ErrorState, Loading, Notice } from '../../components/Interface'
import { navigation } from '../../copy'
import { usePageTitle } from '../../utils/resources'
import { useAuth } from './AuthContext'

function destination(account: SessionAccount, requested: unknown) {
  if (typeof requested === 'string' && /^\/(?!\/)[^\s\\]*$/.test(requested)) {
    const url = new URL(requested, window.location.origin)
    if (url.origin === window.location.origin) {
      const memberPath = /^\/(explore|apps|my-apps|saved|studio|account)(?:\/|$)/.test(url.pathname)
      const adminPath = account.role === 'admin' && /^\/admin(?:\/|$)/.test(url.pathname)
      if (memberPath || adminPath || url.pathname === '/') return url.pathname + url.search + url.hash
    }
  }
  if (account.start_in_my_apps) return '/my-apps'
  return account.role === 'admin' ? '/admin' : '/'
}

export default function SignIn({ register = false }: { register?: boolean }) {
  const title = register ? navigation.signUp : navigation.signIn
  usePageTitle(title)
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const requested: unknown = location.state?.returnTo
  const prompt = typeof location.state?.prompt === 'string' ? location.state.prompt : null
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>()
  const Icon = register ? UserRoundPlus : KeyRound

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const username = String(form.get('username'))
    const password = String(form.get('password'))
    setPending(true)
    setError(undefined)
    try {
      const account = register
        ? await auth.signUp({
          username, password, display_name: String(form.get('display_name')),
          confirm_password: String(form.get('confirm_password')),
        })
        : await auth.signIn(username, password)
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
        <div className="empty-icon"><Icon size={23} aria-hidden="true" /></div>
        <h1>{title}</h1>
        {prompt && !register && <p>{prompt}</p>}
        {register && auth.registrationError && <ErrorState error={auth.registrationError} retry={auth.retryRegistration} />}
        {register && !auth.registration && !auth.registrationError && <Loading label="Checking sign-up…" />}
        {register && auth.registration?.enabled === false && <p>Sign-up is disabled for this catalog.</p>}
        {(!register || auth.registration?.enabled) && (
          <form className="form-stack" onSubmit={submit}>
            <label className="field"><span id="auth-username">Username</span>
              <input name="username" required maxLength={40} autoComplete="username" autoCapitalize="none" spellCheck={false}
                aria-labelledby="auth-username" aria-describedby={register ? 'username-hint' : undefined} />
              {register && <small id="username-hint">Use 3–40 letters, numbers, dots, underscores, or hyphens. Start with a letter or number.</small>}
            </label>
            {register && <label className="field"><span>Display name</span>
              <input name="display_name" required maxLength={80} autoComplete="nickname" />
            </label>}
            <label className="field"><span id="auth-password">Password</span>
              <input name="password" type="password" required maxLength={128}
                aria-labelledby="auth-password" aria-describedby={register ? 'password-hint' : undefined}
                minLength={register ? auth.registration?.minimum_length : undefined}
                autoComplete={register ? 'new-password' : 'current-password'} />
              {register && <small id="password-hint">Minimum length · {auth.registration?.minimum_length}</small>}
            </label>
            {register && <label className="field"><span>Confirm password</span>
              <input name="confirm_password" type="password" required maxLength={128} autoComplete="new-password" />
            </label>}
            <Notice error={error} />
            <button className="button primary" type="submit" disabled={pending}>
              {pending ? (register ? 'Creating your account…' : 'Signing in…') : title}
            </button>
          </form>
        )}
        {register ? <p>Already have an account? <Link className="text-link" to="/sign-in" state={location.state}>{navigation.signIn}</Link></p>
          : auth.registration?.enabled && <p>New to VibeHub? <Link className="text-link" to="/sign-up" state={location.state}>{navigation.signUp}</Link></p>}
      </div>
    </div>
  )
}
