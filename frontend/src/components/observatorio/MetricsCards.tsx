import { useMemo } from 'react'
import { useMetrics } from '../../hooks/useMetrics'
import { useTraceHistory } from '../../lib/traceHistoryContext'
import { deriveRunMetrics } from '../../lib/deriveRunMetrics'
import { AGENT_LABELS } from '../../lib/agentStyles'
import { formatMs, formatPct, formatUsd } from '../../lib/format'
import type { Agent } from '../../types'

/**
 * Tarjetas de métricas: tamaño de la KB, noticias, y métricas reales del backend
 * (GET /api/metrics -> consultas.*: latencia media, costo medio, % evidencia verificada,
 * conflictos detectados). Se complementa con la última corrida en vivo de esta sesión
 * (lastRun) solo como respaldo cuando el backend aún no tiene historial agregado.
 */
export function MetricsCards({ section }: { section: 'normas' | 'actividad' }) {
  const { data, loading, error } = useMetrics()
  const { lastRun } = useTraceHistory()
  const runMetrics = useMemo(() => deriveRunMetrics(lastRun), [lastRun])
  const consultas = data?.consultas

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-bold text-slate-900">{section === 'normas' ? 'Documentos y versiones' : 'Métricas del sistema'}</h2>

      {error && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-base font-semibold text-amber-800">{error}</p>
      )}
      {loading && !data && <p className="text-base text-slate-500">Cargando métricas…</p>}

      {section === 'normas' && <><div className="metric-grid">
        <MetricCard label="Normas" value={data ? String(data.n_normas) : '—'} />
        <MetricCard label="Fragmentos indexados" value={data ? String(data.n_chunks) : '—'} />
        <MetricCard label="Base actualizada" value={data ? formatDate(data.ultima_actualizacion) : '—'} />
      </div>

      {data && data.normas.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200">
          <table aria-label="Catálogo normativo" className="w-full text-left text-base">
            <thead className="bg-slate-100 text-sm text-slate-600">
              <tr>
                <th className="px-3 py-2">Norma</th>
                <th className="px-3 py-2">Versión</th>
                <th className="px-3 py-2">Fragmentos</th>
                <th className="px-3 py-2">Fuente</th>
              </tr>
            </thead>
            <tbody>
              {data.normas.map((n) => (
                <tr key={n.norma} className="border-t border-slate-200">
                  <td className="px-3 py-2 font-semibold">{n.norma}</td>
                  <td className="px-3 py-2">{n.version}</td>
                  <td className="px-3 py-2">{n.n_chunks}</td>
                  <td className="px-3 py-2">
                    <a href={n.url} target="_blank" rel="noopener noreferrer" className="text-blue-700 underline">
                      Ver fuente
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      </>}

      {section === 'actividad' && <>
      <h3 className="text-lg font-bold text-slate-900">Consultas en vivo</h3>
      <p className="text-slate-600">Origen: historial agregado del servidor.</p>
      {!consultas?.n && (
        <p className="text-base text-slate-500">
          Sin datos aún: todavía no hay consultas en vivo completadas en este servidor. Los promedios aparecen tras la primera.
        </p>
      )}
      {!!consultas?.n && (
        <>
          <div className="metric-grid">
            <MetricCard label="Consultas totales" value={String(consultas.n)} />
            <MetricCard label="Latencia media" value={formatMs(consultas.latencia_media_ms)} />
            <MetricCard label="Costo medio por consulta" value={formatUsd(consultas.costo_medio_usd)} />
            <MetricCard label="% evidencia verificada" value={formatPct(consultas.pct_evidencia_verificada)} />
            <MetricCard label="Conflictos detectados" value={String(consultas.conflictos_detectados ?? '—')} />
          </div>
          {Object.keys(consultas.latencia_por_agente ?? {}).length > 0 && (
            <div className="flex flex-wrap gap-3">
              {Object.entries(consultas.latencia_por_agente ?? {}).map(([agent, ms]) => (
                <span key={agent} className="agent-time">
                  {AGENT_LABELS[agent as Agent] ?? agent}: {formatMs(ms)}
                </span>
              ))}
            </div>
          )}
        </>
      )}

      <h3 className="text-lg font-bold text-slate-900">Última consulta en vivo de esta sesión</h3>
      <p className="text-slate-600">Origen: operaciones recibidas durante esta sesión.</p>
      {!runMetrics && (
        <p className="text-base text-slate-500">
          Todavía no hay una consulta completada en esta sesión. Inicia una consulta en vivo para ver su costo y latencia.
        </p>
      )}
      {runMetrics && (
        <div className="metric-grid">
          <MetricCard label="Costo por consulta" value={formatUsd(runMetrics.totalCostUsd)} />
          <MetricCard
            label="% operaciones con cita"
            value={runMetrics.claimsWithEvidencePct != null ? `${runMetrics.claimsWithEvidencePct}%` : '—'}
          />
          <MetricCard label="Conflictos detectados" value={String(runMetrics.conflictsDetected)} />
          <MetricCard label="Operaciones" value={String(lastRun.length)} />
        </div>
      )}
      {runMetrics && runMetrics.avgLatencyByAgent.length > 0 && (
        <div className="flex flex-wrap gap-3">
          {runMetrics.avgLatencyByAgent.map((a) => (
            <span key={a.agent} className="agent-time">
              {AGENT_LABELS[a.agent as Agent] ?? a.agent}: {a.avgMs} ms
            </span>
          ))}
        </div>
      )}
      </>}
    </div>
  )
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="border-l border-slate-200 py-2 pl-3">
      <p className="text-2xl font-bold text-slate-900">{value}</p>
      <p className="text-sm font-medium text-slate-500">{label}</p>
    </div>
  )
}

function formatDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleDateString('es-PE', { dateStyle: 'medium' })
}
