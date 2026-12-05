import { useEffect, useState } from 'react'
import { fetchJson } from '../lib/api'
import type { KbSearchResponse } from '../types'

const concepts = [
  { pattern: /\b(temblor(?:es)?|terremotos?|sismos?)\b/, term: 'diseño sismorresistente' },
  { pattern: /\b(cimientos?|zapatas?|cimentacion)\b/, term: 'cimentación' },
  { pattern: /\b(deslizamientos?|derrumbes?|huaicos?)\b/, term: 'estabilidad de taludes' },
  { pattern: /\b(suelo blando|terreno blando|rellenos?)\b/, term: 'perfil de suelo' },
  { pattern: /\b(junta sismica|separacion entre edificios)\b/, term: 'separación sísmica' },
]

export function useKbSearch(query: string, limit = 10) {
  const [data, setData] = useState<KbSearchResponse | null>(null)
  const [related, setRelated] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const q = query.trim()
    setRelated(false)
    setError(null)
    if (!q) {
      setData(null)
      setLoading(false)
      return
    }

    const normalized = q.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '')
    const concept = concepts.find(({ pattern }) => pattern.test(normalized))?.term
    const controller = new AbortController()
    const { signal } = controller
    setLoading(true)
    setData(null)

    function search(term: string) {
      const params = new URLSearchParams({ q: term, limit: String(limit) })
      return fetchJson<KbSearchResponse>(`/api/kb/search?${params}`, signal)
    }

    const timer = window.setTimeout(async () => {
      try {
        const exact = await search(q)
        const results = new Map(exact.results.map((result) => [result.chunk_id, result]))
        if (concept && concept.toLowerCase() !== q.toLowerCase() && results.size < limit) {
          const matches = await search(concept).catch(() => null)
          for (const result of matches?.results ?? []) {
            if (results.size >= limit) break
            if (!results.has(result.chunk_id)) results.set(result.chunk_id, result)
          }
        }
        if (signal.aborted) return
        setRelated(results.size > exact.results.length)
        setData({ ...exact, results: [...results.values()] })
      } catch {
        if (!signal.aborted) setError('No se pudo buscar en la base de conocimiento.')
      } finally {
        if (!signal.aborted) setLoading(false)
      }
    }, 300)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [query, limit])

  return { data, loading, error, related }
}
