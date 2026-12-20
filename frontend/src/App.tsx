import { lazy, Suspense } from 'react'
import { Link, Navigate, Route, Routes } from 'react-router-dom'
import { EmptyState, Loading } from './components/Interface'
import { CatalogProvider } from './features/catalog/CatalogContext'
import Detail from './features/catalog/Detail'
import Explore from './features/catalog/Explore'
import Home from './features/catalog/Home'
import { AuthProvider } from './features/creator/AuthContext'
import SignIn from './features/creator/SignIn'
import { Dashboard, StaffGate, StaffLayout } from './features/creator/Workspace'
import SavedPage from './features/favorites/SavedPage'
import { AccountPage, PersonalGate } from './features/my-apps/Account'
import { Shell } from './layouts/Shell'

const Editor = lazy(() => import('./features/creator/Editor').then(module => ({ default: module.Editor })))
const Preview = lazy(() => import('./features/creator/Editor').then(module => ({ default: module.Preview })))
const Categories = lazy(() => import('./features/creator/Administration').then(module => ({ default: module.CategoriesAdmin })))
const Accounts = lazy(() => import('./features/creator/Administration').then(module => ({ default: module.AccountsAdmin })))
const MyApps = lazy(() => import('./features/my-apps/MyApps').then(module => ({ default: module.MyApps })))
const ConnectionEditor = lazy(() => import('./features/my-apps/ConnectionEditor').then(module => ({ default: module.ConnectionEditor })))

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
              <Route path="saved" element={<SavedPage />} />
              <Route path="sign-in" element={<SignIn />} />
              <Route element={<PersonalGate />}>
                <Route path="my-apps" element={<MyApps />} />
                <Route path="my-apps/new" element={<ConnectionEditor />} />
                <Route path="my-apps/:id/edit" element={<ConnectionEditor />} />
                <Route path="account" element={<AccountPage />} />
              </Route>
              <Route element={<StaffGate />}>
                <Route path="creator" element={<StaffLayout />}>
                  <Route index element={<Dashboard />} />
                  <Route path="apps/new" element={<Editor isNew />} />
                  <Route path="apps/:id" element={<Editor />} />
                  <Route path="apps/:id/preview" element={<Preview />} />
                </Route>
              </Route>
              <Route element={<StaffGate admin />}>
                <Route path="admin" element={<StaffLayout admin />}>
                  <Route index element={<Dashboard admin />} />
                  <Route path="review" element={<Dashboard admin review />} />
                  <Route path="categories" element={<Categories />} />
                  <Route path="creators" element={<Accounts />} />
                  <Route path="apps/new" element={<Editor admin isNew />} />
                  <Route path="apps/:id" element={<Editor admin />} />
                  <Route path="apps/:id/preview" element={<Preview admin />} />
                </Route>
              </Route>
              <Route path="*" element={<div className="container page">
                <EmptyState title="Page not found" description="Browse the catalog or head back to the VibeHub homepage.">
                  <Link className="button primary" to="/">Go to home</Link>
                </EmptyState>
              </div>} />
            </Route>
          </Routes>
        </Suspense>
      </CatalogProvider>
    </AuthProvider>
  )
}
