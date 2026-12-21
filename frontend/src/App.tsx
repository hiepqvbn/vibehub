import { lazy, Suspense } from 'react'
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { EmptyState, Loading } from './components/Interface'
import { AdminLayout, InfrastructureAdmin, Overview, SettingsAdmin } from './features/admin/AdminConsole'
import { PackagesAdmin } from './features/admin/Packages'
import { MemberGate } from './features/auth/AccessGate'
import { AuthProvider } from './features/auth/AuthContext'
import SignIn from './features/auth/SignIn'
import { CatalogProvider } from './features/catalog/CatalogContext'
import Detail from './features/catalog/Detail'
import Explore from './features/catalog/Explore'
import Home from './features/catalog/Home'
import SavedPage from './features/favorites/SavedPage'
import { AccountPage } from './features/my-apps/Account'
import { AddApp, InstallFromStudio, InstallPage } from './features/my-apps/InstallPackages'
import { Dashboard, StudioLayout } from './features/studio/Workspace'
import { Shell } from './layouts/Shell'

const Editor = lazy(() => import('./features/studio/Editor').then(module => ({ default: module.Editor })))
const Preview = lazy(() => import('./features/studio/Editor').then(module => ({ default: module.Preview })))
const ImportApplication = lazy(() => import('./features/studio/ImportApplication'))
const Categories = lazy(() => import('./features/admin/Administration').then(module => ({ default: module.CategoriesAdmin })))
const Accounts = lazy(() => import('./features/admin/Administration').then(module => ({ default: module.AccountsAdmin })))
const MyApps = lazy(() => import('./features/my-apps/MyApps').then(module => ({ default: module.MyApps })))
const ConnectionEditor = lazy(() => import('./features/my-apps/ConnectionEditor').then(module => ({ default: module.ConnectionEditor })))

function LegacyStudio() {
  const { pathname, search, hash } = useLocation()
  return <Navigate to={'/studio' + pathname.slice('/creator'.length) + search + hash} replace />
}

export default function App() {
  return (
    <AuthProvider>
      <CatalogProvider>
        <Suspense fallback={<Loading />}>
          <Routes>
            <Route element={<Shell />}>
              <Route index element={<Home />} />
              <Route path="explore" element={<Explore />} />
              <Route path="apps" element={<Navigate to="/explore" replace />} />
              <Route path="apps/:slug" element={<Detail />} />
              <Route path="sign-in" element={<SignIn key="sign-in" />} />
              <Route path="sign-up" element={<SignIn key="sign-up" register />} />
              <Route path="creator/*" element={<LegacyStudio />} />
              <Route element={<MemberGate />}>
                <Route path="saved" element={<SavedPage />} />
                <Route path="my-apps" element={<MyApps />} />
                <Route path="my-apps/add" element={<AddApp />} />
                <Route path="my-apps/install-from-studio" element={<InstallFromStudio />} />
                <Route path="my-apps/install" element={<InstallPage />} />
                <Route path="my-apps/install/studio/:listingId" element={<InstallPage />} />
                <Route path="my-apps/install/:slug" element={<InstallPage />} />
                <Route path="my-apps/new" element={<ConnectionEditor />} />
                <Route path="my-apps/:id/edit" element={<ConnectionEditor />} />
                <Route path="account" element={<AccountPage />} />
                <Route path="studio" element={<StudioLayout />}>
                  <Route index element={<Dashboard />} />
                  <Route path="import" element={<ImportApplication />} />
                  <Route path="apps/new" element={<Editor isNew />} />
                  <Route path="apps/:id" element={<Editor />} />
                  <Route path="apps/:id/preview" element={<Preview />} />
                </Route>
              </Route>
              <Route path="*" element={<div className="container page">
                <EmptyState title="Page unavailable" description="Browse Explore or head back to the VibeHub homepage.">
                  <Link className="button primary" to="/">Go to home</Link>
                </EmptyState>
              </div>} />
            </Route>
            <Route element={<MemberGate admin />}>
              <Route path="admin" element={<AdminLayout />}>
                <Route index element={<Overview />} />
                <Route path="vibers" element={<Accounts />} />
                <Route path="creators" element={<Navigate to="/admin/vibers" replace />} />
                <Route path="apps" element={<Dashboard admin />} />
                <Route path="review" element={<Dashboard admin review />} />
                <Route path="categories" element={<Categories />} />
                <Route path="packages" element={<PackagesAdmin />} />
                <Route path="infrastructure" element={<InfrastructureAdmin />} />
                <Route path="settings" element={<SettingsAdmin />} />
                <Route path="apps/new" element={<Navigate to="/studio/apps/new" replace />} />
                <Route path="apps/:id" element={<Editor admin />} />
                <Route path="apps/:id/preview" element={<Preview admin />} />
              </Route>
            </Route>
          </Routes>
        </Suspense>
      </CatalogProvider>
    </AuthProvider>
  )
}
