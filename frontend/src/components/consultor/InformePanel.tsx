import type { InformeAccion, InformeResponse } from '../../types'
import { AGENT_LABELS } from '../../lib/agentStyles'
import { formatMs, formatPct, formatSoles, formatSolesRange, formatUsd } from '../../lib/format'
import type { Agent } from '../../types'

interface InformePanelProps {
  informe: InformeResponse | null
  section: 'acciones' | 'resumen' | 'evidencias' | 'presupuesto'
  loading?: boolean
  error?: string | null
}

const SEVERIDAD_STYLES: Record<string, string> = {
  critico: 'border-red-400 bg-red-50 text-red-800',
  critica: 'border-red-400 bg-red-50 text-red-800',
  advertencia: 'border-amber-400 bg-amber-50 text-amber-800',
  baja: 'border-slate-300 bg-slate-50 text-slate-700',
}

/** Informe final (GET /api/consulta/{id}/informe): resumen, acciones, presupuesto, verificación y métricas. */
export function InformePanel({ informe, section, loading, error }: InformePanelProps) {
  if (loading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-base text-slate-500">
        Generando el informe final…
      </div>
    )
  }

  if (error) {
    return (
      <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-base font-semibold text-amber-800">
        No se pudo obtener el informe final: {error}
      </div>
    )
  }

  if (!informe) return null

  const available = typeof informe.input.presupuesto_soles === 'number' ? informe.input.presupuesto_soles : null
  const scale = Math.max(1, available ?? 0, ...informe.presupuesto.escenarios.map((scenario) => scenario.max_soles))
  const acciones = [...informe.acciones].sort((a, b) => a.prioridad - b.prioridad)

  if (section === 'acciones' && !acciones.length) return null

  return (
    <div className={`surface report-section ${section === 'acciones' ? 'priority-actions' : ''}`}>
      {section === 'resumen' && <div>
        <h3 className="text-lg font-bold text-slate-900">Resumen</h3>
        <p className="mt-1 text-base leading-relaxed text-slate-800">{informe.resumen}</p>
      </div>}

      {section === 'acciones' && (
        <div>
          <h3 className="text-lg font-bold text-slate-900">Acciones prioritarias</h3>
          <ol className="mt-2">
            <PriorityAction action={acciones[0]} />
          </ol>
          {acciones.length > 1 && <details className="technical-details mt-2">
            <summary>{acciones.length === 2 ? 'Ver la siguiente acción' : `Ver las otras ${acciones.length - 1} acciones`}</summary>
            <ol start={2} className="mt-2">{acciones.slice(1).map((action, index) => <PriorityAction key={index} action={action} />)}</ol>
          </details>}
        </div>
      )}

      {section === 'resumen' && informe.que_no_sabemos.length > 0 && (
        <div className="rounded-lg border-2 border-amber-300 bg-amber-50 p-3">
          <h3 className="text-base font-semibold text-amber-800">Qué no sabemos</h3>
          <ul className="mt-1 list-disc pl-5 text-base text-amber-900">
            {informe.que_no_sabemos.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      {section === 'evidencias' && <div>
        <h3 className="text-lg font-bold text-slate-900">Verificación documental</h3>
        <p className="mt-1 text-base font-semibold">
          {informe.verificacion.aprobado ? (
            <span className="text-emerald-700">Revisión documental completada</span>
          ) : (
            <span className="text-red-700">Revisión documental con observaciones</span>
          )}
          {' · '}
          <span className="text-slate-600">
            {formatPct(informe.verificacion.pct_evidencia_verificada)} de evidencia verificada
          </span>
        </p>
        <p className="mt-2 text-slate-600">La coincidencia textual no verifica la vigencia de la norma ni su aplicación al predio.</p>
        {informe.verificacion.hallazgos.length > 0 && (
          <ul className="mt-2 flex flex-col gap-2">
            {informe.verificacion.hallazgos.map((h, i) => (
              <li
                key={i}
                className={`rounded-lg border-2 p-3 text-base ${
                  SEVERIDAD_STYLES[h.severidad.toLowerCase()] ?? 'border-slate-300 bg-slate-50 text-slate-700'
                }`}
              >
                <p className="font-semibold">
                  {h.severidad} · nodo {h.nodo_id}
                </p>
                <p className="mt-1">{h.problema}</p>
                {h.frase ? (
                  <>
                    <p className="mt-1">
                      <span className="font-semibold">Frase marcada:</span> «{h.frase}»
                    </p>
                    <p className="mt-1">
                      <span className="font-semibold">Redacción segura:</span> {h.redaccion_segura}
                    </p>
                  </>
                ) : (
                  <p className="mt-1">
                    <span className="font-semibold">Qué hacer:</span> {h.correccion_sugerida}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>}

      {section === 'presupuesto' && (
        <div>
          <h3 className="text-lg font-bold text-slate-900">Escenarios de presupuesto</h3>
          <p className="mt-1 text-slate-600">{available === null ? 'Presupuesto disponible sin declarar.' : <>Presupuesto disponible: <strong>{formatSoles(available)}</strong></>}</p>
          {informe.presupuesto.escenarios.length > 0 && <div className="budget-axis" aria-hidden="true"><span>S/ 0</span><span>{formatSoles(scale / 2)}</span><span>{formatSoles(scale)}</span></div>}
          {informe.presupuesto.escenarios.length === 0 && <p>No se calcularon escenarios.</p>}
          <div className="mt-2 flex flex-col gap-2">
            {available !== null && informe.presupuesto.escenarios.length > 0 && <p className="budget-key">Marca vertical: presupuesto disponible</p>}
            {informe.presupuesto.escenarios.map((esc, i) => (
              <div key={i} className="border-b border-slate-200 py-3 last:border-b-0">
                <p className="text-base font-bold text-slate-900">{esc.nombre}</p>
                <p className="text-lg font-bold text-slate-900">
                  {formatSolesRange(esc.min_soles, esc.max_soles)}
                </p>
                <div className="budget-track" aria-hidden="true">
                  <span className="budget-range" style={{ left: `${100 * esc.min_soles / scale}%`, width: `${100 * (esc.max_soles - esc.min_soles) / scale}%` }} />
                  {available !== null && <span className="budget-marker" style={{ left: `${100 * available / scale}%` }} />}
                </div>
                {esc.comparacion && (
                  <p className="mt-1 text-sm font-medium text-slate-800">
                    {esc.comparacion.estado === 'dentro'
                      ? 'Tu presupuesto está dentro del rango estimado. Podría alcanzar según el costo final.'
                      : esc.comparacion.estado === 'debajo'
                        ? `Te faltan ${formatSoles(esc.comparacion.diferencia_soles)} para llegar al mínimo estimado.`
                        : `Tu presupuesto supera en ${formatSoles(esc.comparacion.diferencia_soles)} el extremo superior estimado.`}
                  </p>
                )}
                {esc.supuestos.length > 0 && (
                  <ul className="mt-1 list-disc pl-5 text-sm text-slate-600">
                    {esc.supuestos.map((s, j) => (
                      <li key={j}>{s}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {section === 'resumen' && <details className="technical-details" open>
        <summary>Tiempo y costo de esta consulta (por agente)</summary>
        <div className="mt-2 flex flex-wrap gap-4 text-base text-slate-700">
          <span>Total: {formatMs(informe.metrics.total_ms)}</span>
          <span>Costo: {formatUsd(informe.metrics.cost_usd)}</span>
        </div>
        {Object.keys(informe.metrics.por_agente).length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {Object.entries(informe.metrics.por_agente).map(([agent, m]) => (
              <span key={agent} className="rounded-full bg-slate-100 px-3 py-1.5 text-sm font-semibold text-slate-700">
                {AGENT_LABELS[agent as Agent] ?? agent}
                {m.latency_ms != null ? `: ${formatMs(m.latency_ms)}` : ''}
                {m.cost_usd != null ? ` · ${formatUsd(m.cost_usd)}` : ''}
              </span>
            ))}
          </div>
        )}
      </details>}
    </div>
  )
}

function PriorityAction({ action }: { action: InformeAccion }) {
  return <li className="priority-item">
    <p className="font-bold"><span className="priority-number" aria-label={`Prioridad ${action.prioridad}`}>{action.prioridad}</span>{action.accion}</p>
    <p className="mt-0.5 text-slate-600">{action.por_que}</p>
  </li>
}
