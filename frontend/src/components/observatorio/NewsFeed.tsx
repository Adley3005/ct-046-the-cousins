import { useMemo, useState } from 'react'
import { useNews } from '../../hooks/useNews'

const RANGES = [
  { id: 'all', label: 'Todas' },
  { id: '24h', label: 'Últimas 24 h' },
  { id: '7d', label: 'Últimos 7 días' },
] as const

/** Feed de noticias/normas en tiempo real (scraper), con filtros por tema, fuente y fecha. */
export function NewsFeed() {
  const { data, loading, error } = useNews({ limit: 50 })
  const [tag, setTag] = useState<string>('all')
  const [source, setSource] = useState<string>('all')
  const [visibleCount, setVisibleCount] = useState(10)
  const [range, setRange] = useState<(typeof RANGES)[number]['id']>('all')

  const allTags = useMemo(() => {
    const set = new Set<string>()
    for (const item of data?.items ?? []) for (const t of item.tags) set.add(t)
    return Array.from(set).sort()
  }, [data])

  const allSources = useMemo(() => {
    const set = new Set<string>()
    for (const item of data?.items ?? []) set.add(item.source)
    return Array.from(set).sort()
  }, [data])

  const filtered = useMemo(() => {
    const now = Date.now()
    return (data?.items ?? []).filter((item) => {
      if (tag !== 'all' && !item.tags.includes(tag)) return false
      if (source !== 'all' && item.source !== source) return false
      if (range !== 'all') {
        const ageMs = now - new Date(item.published_at).getTime()
        const maxMs = range === '24h' ? 24 * 3600 * 1000 : 7 * 24 * 3600 * 1000
        if (!Number.isFinite(ageMs) || ageMs > maxMs) return false
      }
      return true
    })
  }, [data, tag, source, range])

  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex flex-col gap-1 sm:flex-row sm:flex-wrap sm:items-baseline sm:justify-between sm:gap-x-4">
        <h2 className="text-xl font-bold text-slate-900">Noticias y publicaciones</h2>
        {data?.updated_at && <span className="text-sm text-slate-500">Última sincronización: {formatDate(data.updated_at, true)}</span>}
      </div>

      <div className="flex flex-wrap gap-3 text-base" onChange={() => setVisibleCount(10)}>
        <FilterSelect label="Tema" value={tag} onChange={setTag} options={[{ id: 'all', label: 'Todos' }, ...allTags.map((t) => ({ id: t, label: t }))]} />
        <FilterSelect
          label="Fuente"
          value={source}
          onChange={setSource}
          options={[{ id: 'all', label: 'Todas' }, ...allSources.map((s) => ({ id: s, label: s }))]}
        />
        <FilterSelect label="Fecha" value={range} onChange={(v) => setRange(v as (typeof RANGES)[number]['id'])} options={RANGES} />
      </div>

      {loading && <p role="status" className="text-base text-slate-500">Cargando noticias…</p>}
      {error && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-base font-semibold text-amber-800">{error}</p>
      )}
      {!loading && !error && filtered.length === 0 && (
        <p className="text-base text-slate-500">Todavía no hay noticias que coincidan con el filtro.</p>
      )}

      <ul className="news-grid">
        {filtered.slice(0, visibleCount).map((item) => (
          <li key={item.id} className="news-entry">
            <div className="mb-1 flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-800">{item.source}</span>
              {item.tags.slice(0, 3).map((t) => (
                <span key={t} className="text-xs text-slate-600">
                  {t}
                </span>
              ))}
              <time className="text-sm text-slate-600" dateTime={item.published_at}>Publicado: {formatDate(item.published_at)}</time>
            </div>
            <a
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-lg font-bold text-blue-800 underline hover:text-blue-900"
            >
              {item.title}
            </a>
            <p className="mt-1 text-base text-slate-700">{item.summary}</p>
          </li>
        ))}
      </ul>
      {filtered.length > visibleCount && <button type="button" className="action-button self-start" onClick={() => setVisibleCount((count) => count + 10)}>
        Mostrar más publicaciones ({filtered.length - visibleCount} restantes)
      </button>}
    </div>
  )
}

function FilterSelect<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: T
  onChange: (value: T) => void
  options: readonly { id: T; label: string }[]
}) {
  return (
    <label className="flex items-center gap-2 font-semibold text-slate-600">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="rounded-lg border border-slate-300 px-2 py-1 text-base font-normal text-slate-800"
      >
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  )
}

function formatDate(iso: string, includeTime = false): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('es-PE', {
    dateStyle: 'medium', timeStyle: includeTime ? 'short' : undefined, timeZone: 'America/Lima',
  }).format(date)
}
