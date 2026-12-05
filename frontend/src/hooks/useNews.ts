import { useCallback, useEffect, useState } from 'react'
import { fetchJson } from '../lib/api'
import type { NewsResponse } from '../types'

export interface UseNewsOptions {
  limit?: number
  tag?: string
  /** Intervalo de refresco en ms (feed "en tiempo real"); 0 desactiva el polling. */
  pollMs?: number
}

export function useNews({ limit = 50, tag, pollMs = 30000 }: UseNewsOptions = {}) {
  const [data, setData] = useState<NewsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const params = new URLSearchParams({ limit: String(limit) })
        if (tag) params.set('tag', tag)
        const json = await fetchJson<NewsResponse>(`/api/news?${params.toString()}`, signal)
        setData(json)
        setError(null)
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setError('No se pudo cargar el feed de noticias. ¿El backend está corriendo?')
      } finally {
        setLoading(false)
      }
    },
    [limit, tag],
  )

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    void load(controller.signal)
    const id = pollMs ? window.setInterval(() => void load(), pollMs) : undefined
    return () => {
      controller.abort()
      if (id) window.clearInterval(id)
    }
  }, [load, pollMs])

  return { data, loading, error, reload: () => void load() }
}
