import { Bookmark, Compass, LayoutDashboard, LayoutGrid, LogIn, UserRound } from 'lucide-react'
import { useEffect } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { Brand } from '../components/Interface'
import { useCatalog } from '../features/catalog/CatalogContext'
import { useAuth } from '../features/creator/AuthContext'
import { SavedProvider } from '../features/favorites/SavedContext'

export function Shell() {
  const catalog = useCatalog()
  const auth = useAuth()
  const { pathname, hash } = useLocation()
  const portal = auth.account ? '/account' : '/sign-in'
  const portalLabel = auth.account ? 'Account' : 'Sign in'
  const PortalIcon = auth.account ? UserRound : LogIn

  useEffect(() => {
    if (!hash) window.scrollTo(0, 0)
  }, [pathname, hash])

  return (
    <SavedProvider demo={catalog.data?.demo ?? false}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="header">
        <div className="container header-inner">
          <Brand />
          <nav className="public-nav" aria-label="Main navigation">
            <NavLink className="nav-home" to="/" end>Home</NavLink>
            <NavLink to="/explore"><Compass size={16} aria-hidden="true" /> Explore</NavLink>
            <NavLink to="/my-apps"><LayoutGrid size={16} aria-hidden="true" /> My Apps</NavLink>
            <NavLink to="/saved"><Bookmark size={16} aria-hidden="true" /> Saved</NavLink>
            {auth.account?.role === 'admin' && <NavLink to="/admin"><LayoutDashboard size={16} aria-hidden="true" /> Admin</NavLink>}
          </nav>
          <Link to={portal} className="button secondary portal-link" aria-label={portalLabel}>
            <PortalIcon size={16} aria-hidden="true" /><span>{portalLabel}</span>
          </Link>
        </div>
      </header>
      {catalog.data?.demo && <div className="demo-bar">Demo catalog · Fictional listings for local development</div>}
      <main id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="footer">
        <div className="container footer-inner">
          <Brand small />
          <Link className="footer-link" to={portal}>{portalLabel}</Link>
        </div>
      </footer>
    </SavedProvider>
  )
}
