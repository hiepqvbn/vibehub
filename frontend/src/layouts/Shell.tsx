import { LayoutDashboard } from 'lucide-react'
import { useEffect } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { Brand } from '../components/Interface'
import { navigation } from '../copy'
import { useCatalog } from '../features/catalog/CatalogContext'
import { useAuth } from '../features/auth/AuthContext'
import { SavedProvider } from '../features/favorites/SavedContext'

export function Shell() {
  const catalog = useCatalog()
  const auth = useAuth()
  const { pathname, hash } = useLocation()

  useEffect(() => {
    if (!hash) window.scrollTo(0, 0)
  }, [pathname, hash])

  return (
    <>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="header">
        <div className="container header-inner">
          <Brand />
          <nav className={auth.account ? 'public-nav member-nav' : 'public-nav'} aria-label="Main navigation">
            <NavLink to="/" end>{navigation.home}</NavLink>
            <NavLink to="/explore">{navigation.explore}</NavLink>
            {auth.account ? <>
              <NavLink to="/my-apps">{navigation.myApps}</NavLink>
              <NavLink to="/saved">{navigation.saved}</NavLink>
              <NavLink to="/studio">{navigation.studio}</NavLink>
              <NavLink to="/account">{navigation.account}</NavLink>
            </> : !auth.loading && <>
              <NavLink to="/sign-in">{navigation.signIn}</NavLink>
              {auth.registration?.enabled && <NavLink to="/sign-up">{navigation.signUp}</NavLink>}
            </>}
          </nav>
          {auth.account?.role === 'admin' && <Link to="/admin" className="button secondary admin-switch">
            <LayoutDashboard size={16} aria-hidden="true" />{navigation.openAdmin}
          </Link>}
        </div>
      </header>
      {catalog.data?.demo && <div className="demo-bar">Demo catalog · Fictional listings for local development</div>}
      <main id="main-content" tabIndex={-1}>
        <SavedProvider key={auth.account?.id ?? 'guest'} accountId={auth.account?.id}>
          <Outlet />
        </SavedProvider>
      </main>
      <footer className="footer">
        <div className="container footer-inner">
          <Brand small />
        </div>
      </footer>
    </>
  )
}
