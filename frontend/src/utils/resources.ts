import { useCallback, useEffect, useState } from 'react'

type Loader<T> = (signal: AbortSignal) => Promise<T>
interface Result<T> {
  load: Loader<T>
  version: number
  data?: T
  error?: Error
}

export function useResource<T>(load: Loader<T>) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<Result<T>>()
  const retry = useCallback(() => setVersion(value => value + 1), [])

  useEffect(() => {
    const controller = new AbortController()
    load(controller.signal).then(
      data => { if (!controller.signal.aborted) setResult({ load, version, data }) },
      error => { if (!controller.signal.aborted) setResult({ load, version, error }) },
    )
    return () => controller.abort()
  }, [load, version])

  const current = result?.load === load && result.version === version ? result : undefined
  return { data: result?.load === load ? result.data : undefined, error: current?.error, loading: !current, retry }
}

export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = title ? `${title} · VibeHub` : 'VibeHub · Useful apps for everyday life'
  }, [title])
}

export function errorText(error: unknown) {
  if (error instanceof TypeError) return 'VibeHub is unreachable right now. Check that the local server is running.'
  return error instanceof Error ? error.message : 'Something went wrong. Try again.'
}

export const dateLabel = new Intl.DateTimeFormat('en', { dateStyle: 'medium' })
