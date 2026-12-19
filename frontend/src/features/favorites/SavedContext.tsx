import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

function readSaved(key: string): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(key) ?? '[]')
    if (Array.isArray(value)) return [...new Set(value.filter(
      (slug): slug is string => typeof slug === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) && slug.length <= 64,
    ))]
  } catch {
    // Saving remains available in memory when the browser blocks storage.
  }
  return []
}

interface SavedState {
  saved: string[]
  toggle: (slug: string) => void
  remove: (slugs: string[]) => void
}

const Context = createContext<SavedState | null>(null)

export function SavedProvider({ demo, children }: { demo: boolean; children: ReactNode }) {
  const storageKey = demo ? 'vibehub.demo.saved.v1' : 'vibehub.saved.v1'
  return <SavedStore key={storageKey} storageKey={storageKey}>{children}</SavedStore>
}

function SavedStore({ storageKey, children }: { storageKey: string; children: ReactNode }) {
  const [saved, setSaved] = useState(() => readSaved(storageKey))

  useEffect(() => {
    const reconcile = (event: StorageEvent) => {
      if (!event.key || event.key === storageKey) setSaved(readSaved(storageKey))
    }
    window.addEventListener('storage', reconcile)
    return () => window.removeEventListener('storage', reconcile)
  }, [storageKey])

  function change(next: string[]) {
    setSaved(next)
    try { localStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Keep the in-memory list. */ }
  }

  return (
    <Context.Provider value={{
      saved,
      toggle: slug => change(saved.includes(slug) ? saved.filter(item => item !== slug) : [slug, ...saved]),
      remove: slugs => change(saved.filter(slug => !slugs.includes(slug))),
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
