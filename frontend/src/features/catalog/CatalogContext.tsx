import { createContext, useCallback, useContext, type ReactNode } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../utils/resources'
import { useAuth } from '../auth/AuthContext'

const Context = createContext<ReturnType<typeof useResource<Awaited<ReturnType<typeof api.catalog>>>> | null>(null)

export function CatalogProvider({ children }: { children: ReactNode }) {
  const { account } = useAuth()
  const load = useCallback((signal: AbortSignal) => api.catalog(signal), [account?.id])
  const catalog = useResource(load)
  return <Context.Provider value={catalog}>{children}</Context.Provider>
}

export function useCatalog() {
  const context = useContext(Context)
  if (!context) throw new Error('Catalog provider is missing.')
  return context
}
