import { createContext, useContext, type ReactNode } from 'react'
import { api } from '../../api/client'
import type { AppCardData } from '../../api/contracts'
import { useResource } from '../../utils/resources'

interface SavedState {
  apps: AppCardData[]
  loading: boolean
  error?: Error
  retry: () => void
  setSaved: (slug: string, saved: boolean) => Promise<void>
}

const Context = createContext<SavedState | null>(null)
const empty = async (): Promise<AppCardData[]> => []

export function SavedProvider({ accountId, children }: { accountId?: number; children: ReactNode }) {
  const saved = useResource(accountId ? api.saved : empty)
  return (
    <Context.Provider value={{
      apps: saved.data ?? [],
      loading: saved.loading,
      error: saved.error,
      retry: saved.retry,
      async setSaved(slug, selected) {
        await api.setSaved(slug, selected)
        saved.retry()
      },
    }}>
      {children}
    </Context.Provider>
  )
}

export function useSaved() {
  const context = useContext(Context)
  if (!context) throw new Error('Saved apps provider is missing.')
  return context
}
