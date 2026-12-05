import { useState } from 'react'
import { useKbSearch } from '../../hooks/useKbSearch'

/** Buscador de la base de conocimiento normativa: norma, artículo, snippet y enlace. */
export function KbSearch() {
  const [query, setQuery] = useState('')
  const { data, loading, error } = useKbSearch(query)

  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-xl font-bold text-slate-900">Buscar en la base de conocimiento</h2>
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Ej. junta sísmica, zona 4, cimentación…"
        className="w-full rounded-lg border border-slate-300 p-3 text-lg"
      />

      {loading && <p className="text-base text-slate-500">Buscando…</p>}
      {error && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-base font-semibold text-amber-800">{error}</p>
      )}
      {!loading && !error && query.trim() && data && data.results.length === 0 && (
        <p className="text-base text-slate-500">Sin resultados para «{query}».</p>
      )}

      <ul className="flex flex-col gap-3">
        {data?.results.map((r) => (
          <li key={r.chunk_id} className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-sm font-bold uppercase tracking-wide text-slate-500">
              {r.norma} · {r.articulo} · v{r.version}
            </p>
            <p className="text-lg font-bold text-slate-900">{r.titulo}</p>
            <p className="mt-1 text-base text-slate-700">{r.snippet}</p>
            <div className="mt-2 flex items-center gap-3 text-sm text-slate-500">
              <a href={r.url} target="_blank" rel="noopener noreferrer" className="font-semibold text-blue-700 underline">
                Abrir fuente ↗
              </a>
              <span>Actualizado: {formatDate(r.retrieved_at)}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

function formatDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleDateString('es-PE', { dateStyle: 'medium' })
}
