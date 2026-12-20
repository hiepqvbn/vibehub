import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, sessionExpiredEvent } from '../../api/client'
import type { SessionAccount } from '../../api/contracts'
import { useResource } from '../../utils/resources'

interface AuthState {
  account: SessionAccount | null | undefined
  loading: boolean
  error?: Error
  retry: () => void
  signIn: (username: string, password: string) => Promise<SessionAccount>
  setStartPage: (myApps: boolean) => Promise<void>
  signOut: () => Promise<void>
}

const Context = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const session = useResource(api.me)
  const [override, setOverride] = useState<SessionAccount | null>()

  useEffect(() => {
    const expire = () => setOverride(null)
    window.addEventListener(sessionExpiredEvent, expire)
    return () => window.removeEventListener(sessionExpiredEvent, expire)
  }, [])

  return (
    <Context.Provider value={{
      account: override === undefined ? session.data : override,
      loading: override === undefined && session.loading,
      error: override === undefined ? session.error : undefined,
      retry: session.retry,
      async signIn(username, password) {
        const account = await api.login(username, password)
        setOverride(account)
        return account
      },
      async signOut() {
        await api.logout()
        setOverride(null)
      },
      async setStartPage(myApps) {
        setOverride(await api.preferences(myApps))
      },
    }}>
      {children}
    </Context.Provider>
  )
}

export function useAuth() {
  const context = useContext(Context)
  if (!context) throw new Error('Auth provider is missing.')
  return context
}
