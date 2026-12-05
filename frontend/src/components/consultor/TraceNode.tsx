import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import type { TraceEvent } from '../../types'
import { AGENT_COLORS, AGENT_LABELS, MODEL_LABELS, STATUS_BORDER, STATUS_LABELS, semaforoColor } from '../../lib/agentStyles'

/** Tipo del nodo de React Flow para la traza: cada nodo envuelve un TraceEvent completo. */
export type TraceFlowNode = Node<{ event: TraceEvent }, 'trace'>

export function TraceNode({ data, selected }: NodeProps<TraceFlowNode>) {
  const { event } = data
  const colors = AGENT_COLORS[event.agent]
  const borderColor = STATUS_BORDER[event.status]
  const isConflicto = event.kind === 'conflicto'
  const isVeredicto = event.kind === 'veredicto'
  const isAlerta = event.kind === 'alerta'
  const isError = event.status === 'error'
  const isRunning = event.status === 'corriendo'

  const background = isError
    ? '#f1f5f9'
    : isConflicto
      ? '#fee2e2'
      : isVeredicto
        ? '#f8fafc'
        : isAlerta
          ? '#fffbeb'
          : colors.bg

  return (
    <div
      className={[
        'rounded-2xl border-[3px] px-4 py-3 shadow-md transition-shadow',
        isRunning ? 'animate-pulse' : '',
        isVeredicto ? 'shadow-xl' : '',
        selected ? 'ring-4 ring-slate-400' : '',
      ].join(' ')}
      style={{ width: 300, background, borderColor: isError || isConflicto ? '#dc2626' : borderColor }}
    >
      <Handle type="target" position={Position.Top} style={{ background: '#64748b', width: 10, height: 10 }} />
      {/* conectores laterales para hijos apilados en columna (layout tipo árbol de carpetas) */}
      <Handle type="target" id="stack-in" position={Position.Left} style={{ opacity: 0, width: 6, height: 6 }} />

      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span
          className="rounded-full px-2.5 py-0.5 text-sm font-bold uppercase tracking-wide text-white"
          style={{ background: colors.border }}
        >
          {AGENT_LABELS[event.agent]}
        </span>
        {event.model && (
          <span className="rounded-full border border-slate-400 bg-white px-2 py-0.5 text-sm font-semibold text-slate-600">
            {MODEL_LABELS[event.model]}
          </span>
        )}
      </div>

      {isError && (
        <div className="mb-1 text-sm font-bold uppercase tracking-wide text-red-700">⛔ Error en este paso</div>
      )}

      {isConflicto && (
        <div className="mb-1 text-sm font-bold uppercase tracking-wide text-red-700">⚠ Conflicto detectado</div>
      )}

      {isAlerta && !isConflicto && !isError && (
        <div className="mb-1 text-sm font-bold uppercase tracking-wide text-amber-700">⚠ Alerta del verificador</div>
      )}

      {isVeredicto && (
        <div className="mb-1.5 flex items-center gap-2">
          <span
            className="inline-block h-5 w-5 rounded-full border-2 border-slate-400"
            style={{ background: semaforoColor(event.status).color }}
          />
          <span className="text-sm font-bold uppercase tracking-wide text-slate-600">Veredicto final</span>
        </div>
      )}

      <p className="break-words text-lg font-semibold leading-snug text-slate-900">{event.title}</p>

      <div className="mt-2 flex items-center justify-between">
        <span className="text-base font-semibold" style={{ color: borderColor }}>
          {STATUS_LABELS[event.status]}
        </span>
        {event.human_decision_needed && (
          <span className="text-sm font-semibold text-slate-600" title="La decisión final la tomas tú">
            👤 decisión humana
          </span>
        )}
      </div>

      {typeof event.confidence === 'number' && (
        <div className="mt-2">
          <div className="h-2.5 w-full rounded-full bg-slate-200">
            <div
              className="h-2.5 rounded-full bg-slate-700"
              style={{ width: `${Math.round(event.confidence * 100)}%` }}
            />
          </div>
          <span className="text-sm text-slate-500">Confianza {Math.round(event.confidence * 100)}%</span>
        </div>
      )}

      {(event.metrics || (event.evidence && event.evidence.length > 0)) && (
        <div className="mt-2 flex flex-wrap gap-3 text-sm text-slate-500">
          {event.metrics?.latency_ms != null && <span>⏱ {event.metrics.latency_ms} ms</span>}
          {event.metrics?.cost_usd != null && <span>💲 {event.metrics.cost_usd.toFixed(4)}</span>}
          {event.evidence && event.evidence.length > 0 && <span>📎 {event.evidence.length} evidencia(s)</span>}
        </div>
      )}

      <Handle type="source" position={Position.Bottom} style={{ background: '#64748b', width: 10, height: 10 }} />
      <Handle type="source" id="stack" position={Position.Left} style={{ opacity: 0, width: 6, height: 6 }} />
    </div>
  )
}
