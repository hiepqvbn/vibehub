import { KeyRound } from 'lucide-react'
import { Link, Outlet, useLocation, type Location } from 'react-router-dom'
import { EmptyState, ErrorState, Loading } from '../../components/Interface'
import { navigation } from '../../copy'
import { useAuth } from './AuthContext'

export function signInIntent(location: Pick<Location, 'pathname' | 'search' | 'hash'>, prompt?: string) {
  return { returnTo: location.pathname + location.search + location.hash, prompt }
}

const memberAreas: Record<string, string> = {
  'my-apps': navigation.myApps, saved: navigation.saved, studio: navigation.studio, account: navigation.account,
}

export function MemberGate({ admin = false }: { admin?: boolean }) {
  const auth = useAuth()
  const location = useLocation()
  const title = admin ? 'Admin Console' : memberAreas[location.pathname.split('/')[1]] ?? 'VibeHub'
  const prompt = `Sign in to continue to ${title}.`

  if (auth.loading) return <div className="container page"><Loading label="Checking sign-in…" /></div>
  if (auth.error) return <div className="container page"><ErrorState error={auth.error} retry={auth.retry} /></div>
  if (!auth.account) return (
    <div className="container page">
      <EmptyState icon={KeyRound} title="Sign in to continue" description={prompt}>
        <Link className="button primary" to="/sign-in" state={signInIntent(location, prompt)}>{navigation.signIn}</Link>
        {auth.registration?.enabled && !admin && (
          <Link className="button secondary" to="/sign-up" state={signInIntent(location, prompt)}>{navigation.signUp}</Link>
        )}
      </EmptyState>
    </div>
  )
  if (admin && auth.account.role !== 'admin') return (
    <div className="container page">
      <EmptyState icon={KeyRound} title="Admin access required" description="The Admin Console is available to administrators.">
        <Link className="button primary" to="/">{navigation.switchView}</Link>
      </EmptyState>
    </div>
  )
  return <Outlet />
}
