import { useEffect, useState } from 'react'
import { fetchJson } from '../lib/api'
import type { KbSearchResponse } from '../types'

export function useKbSearch(query: string, limit = 10) {
  const [data, setData] = useState<KbSearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const q = query.trim()
    if (!q) {
      setData(null)
      setError(null)
      setLoading(false)
      return
    }
    const controller = new AbortController()
    setLoading(true)
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ q, limit: String(limit) })
      fetchJson<KbSearchResponse>(`/api/kb/search?${params.toString()}`, controller.signal)
        .then((json) => {
          setData(json)
          setError(null)
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === 'AbortError') return
          setError('No se pudo buscar en la base de conocimiento.')
        })
        .finally(() => setLoading(false))
    }, 300)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [query, limit])

  return { data, loading, error }
}
