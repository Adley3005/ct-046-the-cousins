import { useMemo, useState } from 'react'
import { useNews } from '../../hooks/useNews'
import type { NewsItem } from '../../types'

const RANGES = [
  { id: 'all', label: 'Todas' },
  { id: '24h', label: 'Últimas 24 h' },
  { id: '7d', label: 'Últimos 7 días' },
] as const

const TIPOS = [
  { id: 'all', label: 'Todos' },
  { id: 'noticia', label: 'Noticias' },
  { id: 'norma', label: 'Normas' },
  { id: 'sismo', label: 'Sismos (IGP)' },
] as const

const ORIGEN_LABEL: Record<string, string> = {
  estado: 'Entidad pública',
  medio_estatal: 'Medio estatal',
  medio_privado: 'Medio privado',
  monitoreo: 'Dato de monitoreo',
}

/** Nombre legible de la región que envía el scraper ("san martin" → "San Martín"). */
const REGION_LABEL: Record<string, string> = {
  nacional: 'Nacional', lima: 'Lima y Callao', ancash: 'Áncash', apurimac: 'Apurímac', huanuco: 'Huánuco',
  junin: 'Junín', 'san martin': 'San Martín', 'madre de dios': 'Madre de Dios', 'la libertad': 'La Libertad',
}

const CATEGORIA_LABEL: Record<string, string> = {
  nucleo: 'Tema central',
  peligros: 'Peligros',
  precios: 'Precios',
  contexto: 'Contexto',
  penaliza: 'Resta puntos',
  dato: 'Dato oficial',
}

function regionLabel(region: string): string {
  return REGION_LABEL[region] ?? region.replace(/\b\p{L}/gu, (c) => c.toUpperCase())
}

const tipoDe = (item: NewsItem) => item.type ?? 'noticia'
const regionDe = (item: NewsItem) => item.region ?? 'nacional'
const origenDe = (item: NewsItem) => item.origen ?? 'medio_privado'

/** Feed de noticias/normas en tiempo real (scraper), con filtros por tipo, región, tema, fuente y fecha. */
export function NewsFeed() {
  const { data, loading, error } = useNews({ limit: 100 })
  const [tipo, setTipo] = useState<(typeof TIPOS)[number]['id']>('all')
  const [region, setRegion] = useState<string>('all')
  const [origen, setOrigen] = useState<string>('all')
  const [tag, setTag] = useState<string>('all')
  const [source, setSource] = useState<string>('all')
  const [range, setRange] = useState<(typeof RANGES)[number]['id']>('all')

  const items = useMemo(() => data?.items ?? [], [data])

  const conteo = useMemo(() => {
    const c = {
      tipo: new Map<string, number>(),
      region: new Map<string, number>(),
      origen: new Map<string, number>(),
      tag: new Set<string>(),
      source: new Set<string>(),
    }
    for (const item of items) {
      c.tipo.set(tipoDe(item), (c.tipo.get(tipoDe(item)) ?? 0) + 1)
      c.region.set(regionDe(item), (c.region.get(regionDe(item)) ?? 0) + 1)
      c.origen.set(origenDe(item), (c.origen.get(origenDe(item)) ?? 0) + 1)
      for (const t of item.tags) c.tag.add(t)
      c.source.add(item.source)
    }
    return c
  }, [items])

  const regiones = useMemo(
    () =>
      Array.from(conteo.region.entries()).sort(([a], [b]) =>
        // Nacional y Lima primero; luego por nombre
        a === 'nacional' ? -1 : b === 'nacional' ? 1 : a === 'lima' ? -1 : b === 'lima' ? 1 : regionLabel(a).localeCompare(regionLabel(b), 'es'),
      ),
    [conteo],
  )

  const filtered = useMemo(() => {
    const now = Date.now()
    return items.filter((item) => {
      if (tipo !== 'all' && tipoDe(item) !== tipo) return false
      if (region !== 'all' && regionDe(item) !== region) return false
      if (origen !== 'all' && origenDe(item) !== origen) return false
      if (tag !== 'all' && !item.tags.includes(tag)) return false
      if (source !== 'all' && item.source !== source) return false
      if (range !== 'all') {
        const ageMs = now - new Date(item.published_at).getTime()
        const maxMs = range === '24h' ? 24 * 3600 * 1000 : 7 * 24 * 3600 * 1000
        if (!Number.isFinite(ageMs) || ageMs > maxMs) return false
      }
      return true
    })
  }, [items, tipo, region, origen, tag, source, range])

  const hayFiltros =
    tipo !== 'all' || region !== 'all' || origen !== 'all' || tag !== 'all' || source !== 'all' || range !== 'all'
  const limpiar = () => {
    setTipo('all')
    setRegion('all')
    setOrigen('all')
    setTag('all')
    setSource('all')
    setRange('all')
  }

  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-bold text-slate-900">Noticias, normas y sismos</h2>
        {data?.updated_at && <span className="text-sm text-slate-500">Actualizado: {formatRelative(data.updated_at)}</span>}
      </div>

      <div className="flex flex-wrap gap-3 text-base">
        <FilterSelect
          label="Tipo"
          value={tipo}
          onChange={setTipo}
          options={TIPOS.map((t) => ({
            id: t.id,
            label: t.id === 'all' ? `${t.label} (${items.length})` : `${t.label} (${conteo.tipo.get(t.id) ?? 0})`,
          }))}
        />
        <FilterSelect
          label="Región"
          value={region}
          onChange={setRegion}
          options={[
            { id: 'all', label: `Todas (${items.length})` },
            ...regiones.map(([r, n]) => ({ id: r, label: `${regionLabel(r)} (${n})` })),
          ]}
        />
        <FilterSelect
          label="Origen"
          value={origen}
          onChange={setOrigen}
          options={[
            { id: 'all', label: `Todos (${items.length})` },
            ...Object.entries(ORIGEN_LABEL)
              .filter(([id]) => conteo.origen.has(id))
              .map(([id, label]) => ({ id, label: `${label} (${conteo.origen.get(id)})` })),
          ]}
        />
        <FilterSelect
          label="Tema"
          value={tag}
          onChange={setTag}
          options={[{ id: 'all', label: 'Todos' }, ...Array.from(conteo.tag).sort().map((t) => ({ id: t, label: t }))]}
        />
        <FilterSelect
          label="Fuente"
          value={source}
          onChange={setSource}
          options={[{ id: 'all', label: 'Todas' }, ...Array.from(conteo.source).sort().map((s) => ({ id: s, label: s }))]}
        />
        <FilterSelect label="Fecha" value={range} onChange={(v) => setRange(v as (typeof RANGES)[number]['id'])} options={RANGES} />
        {hayFiltros && (
          <button type="button" onClick={limpiar} className="text-base font-semibold text-blue-800 underline hover:text-blue-900">
            Quitar filtros
          </button>
        )}
      </div>

      {loading && <p className="text-base text-slate-500">Cargando noticias…</p>}
      {error && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-base font-semibold text-amber-800">{error}</p>
      )}
      {!loading && !error && filtered.length === 0 && (
        <p className="text-base text-slate-500">Todavía no hay noticias que coincidan con el filtro.</p>
      )}
      {!loading && !error && hayFiltros && filtered.length > 0 && (
        <p className="text-sm text-slate-500">
          {filtered.length} de {items.length}
        </p>
      )}

      <ul className="divide-y divide-slate-200 border-t border-slate-200">
        {filtered.map((item) => (
          <li key={item.id} className="py-4">
            <div className="mb-1 flex flex-wrap items-center gap-2">
              {tipoDe(item) === 'norma' && (
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-bold text-indigo-800">Norma</span>
              )}
              {tipoDe(item) === 'sismo' && (
                <span className="rounded-full bg-orange-100 px-2.5 py-0.5 text-xs font-bold text-orange-800">
                  Sismo{typeof item.magnitud === 'number' && ` M${item.magnitud}`}
                </span>
              )}
              <span className="text-sm font-semibold text-slate-800">{item.source}</span>
              <span className="text-xs text-slate-500">{ORIGEN_LABEL[origenDe(item)] ?? origenDe(item)}</span>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">{regionLabel(regionDe(item))}</span>
              {item.tags.slice(0, 3).map((t) => (
                <span key={t} className="text-xs text-slate-600">
                  {t}
                </span>
              ))}
              <span className="text-sm text-slate-400">{formatRelative(item.published_at)}</span>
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
            {tipoDe(item) === 'norma' && (item.ya_en_kb || item.requiere_ingesta_kb) && (
              <p className="mt-1 text-sm font-semibold text-indigo-800">
                {item.ya_en_kb ? 'Ya está en la base de normas del consultor.' : 'Norma técnica nueva: pendiente de cargar en la base de normas.'}
              </p>
            )}
            {item.criterios && Object.keys(item.criterios).length > 0 && (
              <details className="mt-1 text-sm text-slate-600">
                <summary className="cursor-pointer font-semibold text-slate-500 hover:text-slate-700">
                  ¿Por qué aparece?{typeof item.relevance === 'number' && ` · relevancia ${Math.round(item.relevance * 100)} %`}
                </summary>
                <ul className="mt-1 space-y-0.5 pl-4">
                  {Object.entries(item.criterios).map(([cat, terminos]) => (
                    <li key={cat}>
                      <span className="font-semibold">{CATEGORIA_LABEL[cat] ?? cat}:</span> {terminos.map(terminoLegible).join(', ')}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

/** "sismo*" → "sismo…"; expresiones regulares de normas E.0xx → "norma E.0xx". */
function terminoLegible(t: string): string {
  if (t.startsWith('re:')) return 'norma E.0xx'
  return t.replace(/\*/g, '…')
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

function formatRelative(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const diffMs = Date.now() - date.getTime()
  const mins = Math.round(diffMs / 60000)
  if (mins < 1) return 'justo ahora'
  if (mins < 60) return `hace ${mins} min`
  const hours = Math.round(mins / 60)
  if (hours < 24) return `hace ${hours} h`
  const days = Math.round(hours / 24)
  return `hace ${days} d`
}
