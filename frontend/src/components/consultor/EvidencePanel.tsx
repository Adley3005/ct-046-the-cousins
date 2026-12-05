import type { TraceEvent } from '../../types'
import { AGENT_LABELS, MODEL_LABELS, STATUS_LABELS } from '../../lib/agentStyles'
import { kbChunkUrl } from '../../lib/api'

interface EvidencePanelProps {
  event: TraceEvent
}

/** Panel derecho: razonamiento en lenguaje simple + citas verificables al hacer clic en un nodo. */
export function EvidencePanel({ event }: EvidencePanelProps) {
  return (
    <div className="flex flex-col gap-4">
      <div>
        <p className="text-sm font-semibold text-slate-500">
          {AGENT_LABELS[event.agent]}
          {event.model ? ` · ${MODEL_LABELS[event.model]}` : ''}
        </p>
        <h2 className="text-xl font-bold leading-snug text-slate-900">{event.title}</h2>
        <p className={`mt-1 text-lg font-semibold ${event.status === 'error' ? 'text-red-700' : 'text-slate-600'}`}>
          Estado: {STATUS_LABELS[event.status]}
        </p>
      </div>

      {event.status === 'error' && (
        <div className="rounded-xl border-2 border-red-400 bg-red-50 p-3 text-lg font-semibold text-red-800">
          Este paso falló. No se debe confiar en su resultado sin revisión.
        </div>
      )}

      {typeof event.confidence === 'number' && (
        <div>
          <p className="mb-1 text-lg font-semibold text-slate-700">
            Confianza estimada del paso: {Math.round(event.confidence * 100)}%
          </p>
          <div className="h-3 w-full rounded-full bg-slate-200">
            <div
              className="h-3 rounded-full bg-slate-700"
              style={{ width: `${Math.round(event.confidence * 100)}%` }}
            />
          </div>
        </div>
      )}

      {event.detail && (
        <div>
          <p className="mb-1 text-lg font-bold text-slate-700">Descripción de la operación</p>
          <p className="whitespace-pre-line text-lg leading-relaxed text-slate-800">{event.detail}</p>
        </div>
      )}

      {event.human_decision_needed && (
        <div className="rounded-xl border-2 border-amber-400 bg-amber-50 p-3 text-lg font-semibold text-amber-800">
          Este paso requiere revisión humana.
        </div>
      )}

      {event.evidence && event.evidence.length > 0 && (
        <div>
          <p className="mb-2 text-lg font-bold text-slate-700">Evidencia citada</p>
          <ul className="flex flex-col gap-3">
            {event.evidence.map((ev, i) => (
              <li key={i} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-lg font-bold text-slate-800">
                    {ev.source} {ev.locator ? `· ${ev.locator}` : ''}
                  </p>
                  {ev.verified === true && (
                    <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-sm font-bold text-emerald-800">
                      Cita verificada
                    </span>
                  )}
                  {ev.verified === false && (
                    <span className="rounded-full bg-red-100 px-2.5 py-0.5 text-sm font-bold text-red-800">
                      Cita no verificable
                    </span>
                  )}
                </div>
                {ev.quote && (
                  <p className="mt-1 text-lg italic leading-relaxed text-slate-700">&ldquo;{ev.quote}&rdquo;</p>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-3 text-base text-slate-500">
                  {ev.url && (
                    <a
                      href={ev.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold text-blue-700 underline hover:text-blue-900"
                    >
                      Abrir fuente oficial ↗
                    </a>
                  )}
                  {ev.chunk_id && (
                    <a
                      href={kbChunkUrl(ev.chunk_id)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold text-slate-700 underline hover:text-slate-900"
                    >
                      Ver texto en la KB ↗
                    </a>
                  )}
                  {ev.retrieved_at && <span>Obtenido: {formatDate(ev.retrieved_at)}</span>}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {event.metrics && (
        <div>
          <p className="mb-1 text-lg font-bold text-slate-700">Costo y latencia</p>
          <div className="flex flex-wrap gap-4 text-lg text-slate-600">
            {event.metrics.latency_ms != null && <span>Latencia: {event.metrics.latency_ms} ms</span>}
            {event.metrics.cost_usd != null && <span>Costo: US$ {event.metrics.cost_usd.toFixed(4)}</span>}
            {event.metrics.tokens_in != null && <span>Tokens de entrada: {event.metrics.tokens_in}</span>}
            {event.metrics.tokens_out != null && <span>Tokens de salida: {event.metrics.tokens_out}</span>}
          </div>
        </div>
      )}

    </div>
  )
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString('es-PE', { dateStyle: 'medium', timeStyle: 'short' })
  } catch {
    return iso
  }
}
