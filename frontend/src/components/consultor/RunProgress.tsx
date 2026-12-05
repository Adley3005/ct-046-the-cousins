import { AGENT_LABELS, STATUS_LABELS } from '../../lib/agentStyles'
import type { Agent, TraceEvent } from '../../types'

export function RunProgress({ events, interrupted, onSelect }: {
  events: TraceEvent[]
  interrupted: boolean
  onSelect: (id: string) => void
}) {
  const agents = Object.entries(AGENT_LABELS) as [Agent, string][]
  const findings = events.filter(({ kind, status }) =>
    status !== 'corriendo' && status !== 'pendiente' && (['alerta', 'conflicto', 'evidencia', 'veredicto'].includes(kind) || ['advertencia', 'critico', 'error'].includes(status)))
  const recent = [...findings].reverse().sort((a, b) =>
    Number(['alerta', 'conflicto'].includes(b.kind)) - Number(['alerta', 'conflicto'].includes(a.kind))).slice(0, 3)

  return (
    <section className="surface run-progress" aria-label="Progreso de la consulta">
      <div>
        <h2>Etapas del análisis</h2>
        <ul className="agent-progress">
          {agents.filter(([agent]) => !['scraper', 'kb'].includes(agent) || events.some((event) => event.agent === agent)).map(([agent, label]) => {
            const operations = events.filter((event) => event.agent === agent)
            const state = operations.some((event) => event.status === 'corriendo')
              ? interrupted ? 'Interrumpido' : 'En curso'
              : operations.some((event) => ['error', 'critico', 'advertencia'].includes(event.status))
                ? 'Con observaciones'
                : operations.some((event) => event.status === 'ok') ? 'Con resultados' : 'Sin actividad'
            return <li key={agent}><strong>{label}</strong><span>{state}</span></li>
          })}
        </ul>
      </div>
      <div>
        <h2>Primeros hallazgos</h2>
        {recent.length ? <ul className="finding-list">{recent.map((event) => (
          <li key={event.id}><button type="button" onClick={() => onSelect(event.id)}>{event.title}</button><span>{STATUS_LABELS[event.status]}</span></li>
        ))}</ul> : <p className="text-slate-600">{interrupted ? 'El análisis se interrumpió antes de registrar hallazgos.' : 'Los hallazgos aparecerán a medida que termine cada operación.'}</p>}
      </div>
    </section>
  )
}
