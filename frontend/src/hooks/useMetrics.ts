import { useCallback, useEffect, useState } from 'react'
import { fetchJson } from '../lib/api'
import type { MetricsResponse } from '../types'

export function useMetrics(pollMs = 30000) {
  const [data, setData] = useState<MetricsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const json = await fetchJson<MetricsResponse>('/api/metrics', signal)
      setData(json)
      setError(null)
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      setError('No se pudieron cargar las métricas del sistema.')
    } finally {
      setLoading(false)
    }
  }, [])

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

  return { data, loading, error }
}
